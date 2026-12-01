"""A photo for an AI recipe, found in a free photo library by the dish name.

IMAGE_SOURCE=pixabay (default): needs a free key from pixabay.com (PIXABAY_API_KEY).
  Pixabay asks to show users where the images are from, to use the returned links only
  to show results for a while (no permanent hotlinking) and to cache requests for 24 hours.
IMAGE_SOURCE=pexels: only for keys issued before autumn 2026 (PEXELS_API_KEY); Pexels has
  paused new keys. Pexels asks for a visible link to Pexels and a photographer credit.

Ollama's experimental image generation was removed from Ollama (v0.32.6), so it is not
offered here anymore.

The page asks for the photo after the recipe is shown, so the recipe never waits for it.
"""

import logging
import re
import time
from dataclasses import dataclass

import httpx

from app.config import settings
from app.services.ai_recipe import AIError
from app.services.names import _singular

log = logging.getLogger(__name__)

PIXABAY_SEARCH = "https://pixabay.com/api/"
PEXELS_SEARCH = "https://api.pexels.com/v1/search"
CACHE_SECONDS = 24 * 60 * 60  # Pixabay: requests must be cached for 24 hours
PER_PAGE = 20  # enough photos to pick the one whose tags fit the recipe best

# Words in a recipe title that say nothing about what the photo should show.
FILLER = {
    "a", "an", "and", "the", "with", "of", "in", "on", "style", "simple", "easy", "quick",
    "cozy", "classic", "homemade", "delicious", "healthy", "hearty", "light", "fresh",
    "creamy", "crispy", "savory", "savoury", "spicy", "sweet", "tasty", "golden", "rustic",
    "weeknight", "gourmet", "one", "pan", "pot", "minute", "minutes", "perfect", "ultimate",
}  # fmt: skip

FAILURES = {
    "disabled": "No photo: add a free Pixabay API key (PIXABAY_API_KEY) to the .env file.",
    "not_found": "No matching photo found.",
    "bad_key": "No photo: the photo service refused the API key. Check the key in .env.",
    "quota": "No photo: the photo service limit is used up for now.",
    "unavailable": "No photo: the photo service did not answer.",
    "timeout": "The photo took too long.",
    "bad_answer": "The photo service gave an answer that could not be read.",
}


@dataclass
class Picture:
    url: str
    provider: str  # "Pixabay" or "Pexels", shown in the credit
    photographer: str | None = None
    photographer_url: str | None = None
    page_url: str | None = None  # the photo on the provider's site
    tags: str = ""  # what the provider says the photo shows (not sent to the page)


_cache: dict[tuple[str, str], tuple[float, list[Picture]]] = {}
CACHE_MAX = 500  # searches kept at most; the oldest go first, so the memory stays small


def _remember(key: tuple[str, str], pictures: list[Picture]) -> None:
    _cache.pop(key, None)
    _cache[key] = (time.monotonic(), pictures)
    while len(_cache) > CACHE_MAX:
        del _cache[next(iter(_cache))]  # dicts keep insertion order: this is the oldest


def _keywords(text: str) -> list[str]:
    words = [_singular(w) for w in re.findall(r"[a-z]+", text.lower())]
    return [w for w in words if w not in FILLER and len(w) > 2]


def queries(title: str, ingredients: list[str]) -> list[str]:
    """Search terms from specific to general: the dish with its main ingredients, the dish,
    then the main ingredients alone. Filler words ("Simple", "Cozy") are left out."""
    dish = list(dict.fromkeys(_keywords(title)))[:4]
    main = [i.strip().lower() for i in ingredients if i and i.strip()][:2]
    missing = [m for m in main if not set(_keywords(m)) <= set(dish)]
    terms = [
        " ".join(dish + missing),  # "rice bowl spinach"
        " ".join(dish),  # "rice bowl"
        " ".join(main),  # "rice spinach"
    ]
    return [t for t in dict.fromkeys(terms) if t]


def score(picture: Picture, title: str, ingredients: list[str]) -> int:
    """How well a photo's tags fit the recipe: main ingredients count double."""
    tags = set(_keywords(picture.tags))
    main = {w for i in ingredients[:3] for w in _keywords(i)}
    dish = set(_keywords(title)) - main
    return 2 * len(main & tags) + len(dish & tags)


async def _get(url: str, params: dict, headers: dict | None = None) -> dict:
    try:
        async with httpx.AsyncClient(timeout=settings.request_timeout_s) as client:
            response = await client.get(url, params=params, headers=headers or {})
    except httpx.TimeoutException as error:
        raise AIError("timeout") from error
    except httpx.HTTPError as error:
        raise AIError("unavailable") from error
    if response.status_code in (400, 401, 403):  # Pixabay answers 400 for a wrong key
        log.warning("Photo service answered HTTP %s: %s", response.status_code, response.text[:120])
        raise AIError("bad_key")
    if response.status_code == 429:
        raise AIError("quota")
    if response.status_code != 200:
        raise AIError("unavailable")
    try:
        return response.json()
    except ValueError as error:
        raise AIError("bad_answer") from error


async def _pixabay(query: str) -> list[Picture]:
    answer = await _get(
        PIXABAY_SEARCH,
        {
            "key": settings.pixabay_api_key,
            "q": query,
            "image_type": "photo",
            "orientation": "horizontal",
            "category": "food",
            "safesearch": "true",
            "per_page": PER_PAGE,
        },
    )
    pictures = []
    for hit in answer.get("hits") or []:
        url = hit.get("largeImageURL") or hit.get("webformatURL")
        if not url:
            continue
        user, user_id = hit.get("user"), hit.get("user_id")
        pictures.append(
            Picture(
                url=url,
                provider="Pixabay",
                photographer=user,
                photographer_url=f"https://pixabay.com/users/{user}-{user_id}/" if user else None,
                page_url=hit.get("pageURL"),
                tags=str(hit.get("tags") or ""),
            )
        )
    return pictures


async def _pexels(query: str) -> list[Picture]:
    answer = await _get(
        PEXELS_SEARCH,
        {"query": query, "orientation": "landscape", "per_page": PER_PAGE},
        {"Authorization": settings.pexels_api_key},
    )
    pictures = []
    for photo in answer.get("photos") or []:
        src = photo.get("src") or {}
        url = src.get("landscape") or src.get("large") or src.get("medium")
        if url:
            pictures.append(
                Picture(
                    url=url,
                    provider="Pexels",
                    photographer=photo.get("photographer"),
                    photographer_url=photo.get("photographer_url"),
                    page_url=photo.get("url"),
                    tags=str(photo.get("alt") or ""),
                )
            )
    return pictures


def _provider():
    if settings.image_source == "pexels" and settings.pexels_api_key:
        return "pexels", _pexels
    if settings.pixabay_api_key:
        return "pixabay", _pixabay
    if settings.pexels_api_key:  # an old Pexels key still works
        return "pexels", _pexels
    return None, None


async def picture_for(title: str, ingredients: list[str], avoid: list[str] | None = None) -> Picture:
    """The photo whose tags fit the dish and its main ingredients best, and that is not
    already on the page (`avoid`). A photo that shows all main ingredients ends the search;
    otherwise the next, more general search may find a better one."""
    name, search = _provider()
    if search is None:
        raise AIError("disabled")
    taken = set(avoid or [])
    main = {w for i in ingredients[:2] for w in _keywords(i)}
    best, best_score = None, -1
    for query in queries(title, ingredients):
        key = (name, query.lower())
        cached = _cache.get(key)
        if cached and time.monotonic() - cached[0] < CACHE_SECONDS:
            pictures = cached[1]
        else:
            pictures = await search(query)
            _remember(key, pictures)
        for picture in pictures:
            if picture.url in taken:
                continue
            points = score(picture, title, ingredients)
            if points > best_score:
                best, best_score = picture, points
        if best and main <= set(_keywords(best.tags)):
            break  # shows every main ingredient: good enough
    if best is None:
        raise AIError("not_found")
    log.info("Photo for '%s' via %s (tags: %s)", title, name, best.tags)
    return best


def failure_message(error: AIError) -> str:
    return FAILURES.get(error.reason, FAILURES["unavailable"])
