"""A picture for an AI recipe.

IMAGE_SOURCE=pexels (default, free): a real photo found by the dish name, then by
its main ingredients. Needs a free API key (PEXELS_API_KEY). Pexels asks for a
visible link to Pexels and a credit for the photographer; the page shows both.

IMAGE_SOURCE=ollama: Ollama paints the dish (OLLAMA_IMAGE_MODEL). Experimental,
macOS only, needs about 13 GB of memory (a Mac with 24 GB or more) and takes much
longer. If it fails and a Pexels key is set, a Pexels photo is used instead.

The page asks for the picture after the recipe is shown, so a slow picture never
holds up the recipe.
"""

import logging
import re
from dataclasses import dataclass

import httpx

from app.config import settings
from app.services.ai_recipe import AIError

log = logging.getLogger(__name__)

PEXELS_SEARCH = "https://api.pexels.com/v1/search"
SIZE = "768x512"  # Ollama: landscape like the recipe cards; smaller is faster

FAILURES = {
    "disabled": "No photo: add a free Pexels API key (PEXELS_API_KEY) to the .env file.",
    "not_found": "No matching photo found.",
    "bad_key": "No photo: Pexels refused the API key. Check PEXELS_API_KEY in .env.",
    "quota": "No photo: the Pexels limit for this hour is used up.",
    "unavailable": "No photo: the picture service did not answer.",
    "no_model": "No picture: the model “{model}” is missing or Ollama is too old. "
    "Run: ollama pull {model}",
    "timeout": "The picture took too long.",
    "bad_answer": "The picture service gave an answer that could not be read.",
}


@dataclass
class Picture:
    url: str
    photographer: str | None = None
    photographer_url: str | None = None
    page_url: str | None = None  # the photo on pexels.com


def queries(title: str, ingredients: list[str]) -> list[str]:
    """Search terms from specific to general: the dish, then its main ingredients."""
    plain = re.sub(r"[^\w\s'-]", " ", title)
    plain = re.sub(r"\s+", " ", plain).strip()
    terms = [plain] if plain else []
    main = [i for i in ingredients if i][:2]
    if main:
        terms.append(" ".join(main) + " dish")
    return terms


async def _pexels(query: str) -> dict:
    try:
        async with httpx.AsyncClient(timeout=settings.request_timeout_s) as client:
            response = await client.get(
                PEXELS_SEARCH,
                params={"query": query, "orientation": "landscape", "per_page": 1},
                headers={"Authorization": settings.pexels_api_key},
            )
    except httpx.TimeoutException as error:
        raise AIError("timeout") from error
    except httpx.HTTPError as error:
        raise AIError("unavailable") from error
    if response.status_code in (401, 403):
        raise AIError("bad_key")
    if response.status_code == 429:
        raise AIError("quota")
    if response.status_code != 200:
        raise AIError("unavailable")
    try:
        return response.json()
    except ValueError as error:
        raise AIError("bad_answer") from error


async def find_photo(title: str, ingredients: list[str]) -> Picture:
    for query in queries(title, ingredients):
        answer = await _pexels(query)
        photos = answer.get("photos") or []
        if not photos:
            continue
        photo = photos[0]
        src = photo.get("src") or {}
        url = src.get("landscape") or src.get("large") or src.get("medium")
        if not url:
            continue
        log.info("Photo for '%s' via '%s'", title, query)
        return Picture(
            url=url,
            photographer=photo.get("photographer"),
            photographer_url=photo.get("photographer_url"),
            page_url=photo.get("url"),
        )
    raise AIError("not_found")


def build_prompt(title: str, ingredients: list[str]) -> str:
    made_with = ", ".join(i for i in ingredients[:6] if i)
    prompt = f"Appetizing food photo of {title}, home-cooked, served on a plate, natural light"
    if made_with:
        prompt += f", made with {made_with}"
    return prompt + ". No text, no people, no hands."


async def _post(body: dict) -> dict:
    url = f"{settings.ollama_url.rstrip('/')}/v1/images/generations"
    try:
        async with httpx.AsyncClient(timeout=settings.ollama_image_timeout_s) as client:
            response = await client.post(url, json=body)
    except httpx.TimeoutException as error:
        raise AIError("timeout") from error
    except httpx.HTTPError as error:
        raise AIError("unavailable") from error

    if response.status_code == 404:  # model not pulled (or Ollama too old for images)
        raise AIError("no_model")
    if response.status_code != 200:
        log.warning("Ollama image answered HTTP %s: %s", response.status_code, response.text[:200])
        raise AIError("unavailable")
    try:
        return response.json()
    except ValueError as error:
        raise AIError("bad_answer") from error


async def generate_image(title: str, ingredients: list[str]) -> str:
    """Ollama image generation. Returns the picture as a data URL."""
    answer = await _post(
        {
            "model": settings.ollama_image_model,
            "prompt": build_prompt(title, ingredients),
            "size": SIZE,
            "response_format": "b64_json",
        }
    )
    try:
        data = answer["data"][0]["b64_json"]
    except (KeyError, IndexError, TypeError) as error:
        raise AIError("bad_answer") from error
    if not isinstance(data, str) or not data:
        raise AIError("bad_answer")
    return f"data:image/png;base64,{data}"


async def picture_for(title: str, ingredients: list[str]) -> Picture:
    if settings.image_source == "ollama" and settings.ollama_image_model:
        try:
            return Picture(url=await generate_image(title, ingredients))
        except AIError as error:
            if not settings.pexels_api_key:
                raise
            log.warning("Ollama picture failed (%s), using Pexels instead", error.reason)
    if settings.pexels_api_key:
        return await find_photo(title, ingredients)
    raise AIError("disabled")


def failure_message(error: AIError) -> str:
    return FAILURES.get(error.reason, FAILURES["unavailable"]).format(
        model=settings.ollama_image_model
    )
