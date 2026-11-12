"""Client for the Spoonacular recipe API.

Two GET requests per search:
1. /recipes/findByIngredients  -> recipe ids + which of our ingredients they use / miss
2. /recipes/informationBulk    -> ingredients with amounts, servings, steps, equipment, image

The key is sent in the x-api-key header so it never shows up in URLs or logs.
"""

import re
from dataclasses import dataclass, field

import httpx

from app.config import settings
from app.services.pantry import is_pantry

BASE_URL = "https://api.spoonacular.com"

# How many recipes to ask for. findByIngredients costs about 1 point + 0.01 per result,
# informationBulk about 1 point per recipe, so we only fetch details for MAX_DETAILS recipes.
SEARCH_NUMBER = 50
MAX_DETAILS = 8

# Spoonacular equipment name -> our appliance (FR-3, FR-12). Checked in this order,
# matched as whole words. Equipment not listed here (bowl, knife, whisk ...) is ignored.
EQUIPMENT_RULES: list[tuple[str, str]] = [
    ("microwave", "microwave"),
    ("dutch oven", "pot"),
    ("oven", "oven"),
    ("baking", "oven"),  # baking sheet, baking pan, baking dish
    ("loaf pan", "oven"),
    ("muffin", "oven"),
    ("casserole", "oven"),
    ("blender", "blender"),
    ("sauce pan", "pot"),
    ("saucepan", "pot"),
    ("pot", "pot"),
    ("frying pan", "pan"),
    ("skillet", "pan"),
    ("wok", "pan"),
    ("griddle", "pan"),
    ("pan", "pan"),
    ("stove", "stove"),
]


class SpoonacularError(Exception):
    """Spoonacular could not be reached, refused the request or answered with something unusable.

    `reason` is one of: "no_key", "bad_key", "quota", "unavailable".
    """

    def __init__(self, message: str, reason: str = "unavailable"):
        super().__init__(message)
        self.reason = reason


# HTTP status of Spoonacular -> reason
STATUS_REASONS = {401: "bad_key", 403: "bad_key", 402: "quota"}


@dataclass
class RecipeIngredient:
    id: int | None
    name: str
    amount: float  # metric
    unit: str
    aisle: str = ""


@dataclass
class Candidate:
    id: int
    title: str
    servings: int
    image: str | None = None
    used: list[str] = field(default_factory=list)  # our groceries the recipe uses (their names)
    used_ids: set[int] = field(default_factory=set)
    missed: list[RecipeIngredient] = field(default_factory=list)  # what we do not have
    ingredients: list[RecipeIngredient] = field(default_factory=list)  # the full list
    steps: list[str] = field(default_factory=list)
    appliances: set[str] = field(default_factory=set)
    ready_in_minutes: int | None = None
    source_url: str | None = None


def map_equipment(name: str) -> str | None:
    name = name.lower()
    for keyword, appliance in EQUIPMENT_RULES:
        if re.search(rf"\b{re.escape(keyword)}\b", name):
            return appliance
    return None


async def _get(client: httpx.AsyncClient, path: str, params: dict) -> list[dict]:
    if not settings.spoonacular_api_key:
        raise SpoonacularError("SPOONACULAR_API_KEY is not set", "no_key")
    try:
        response = await client.get(
            f"{BASE_URL}{path}",
            params=params,
            headers={"x-api-key": settings.spoonacular_api_key},
        )
    except httpx.HTTPError as error:  # no connection, timeout
        raise SpoonacularError(f"{path}: {type(error).__name__} {error}") from error

    if response.status_code != 200:  # 401 wrong key, 402 daily quota used up
        reason = STATUS_REASONS.get(response.status_code, "unavailable")
        raise SpoonacularError(f"{path}: HTTP {response.status_code}", reason)
    try:
        data = response.json()
    except ValueError as error:
        raise SpoonacularError(f"{path}: answer is not JSON") from error
    if not isinstance(data, list):
        raise SpoonacularError(f"unexpected answer from {path}")
    return data


async def find_by_ingredients(client: httpx.AsyncClient, ingredients: list[str]) -> list[dict]:
    return await _get(
        client,
        "/recipes/findByIngredients",
        {
            "ingredients": ",".join(ingredients),
            "number": SEARCH_NUMBER,
            "ranking": 2,  # minimize missing ingredients first
            # We decide ourselves what counts as a pantry basic (services/pantry.py),
            # so Spoonacular must report every missing ingredient.
            "ignorePantry": "false",
        },
    )


async def information_bulk(client: httpx.AsyncClient, ids: list[int]) -> list[dict]:
    return await _get(
        client,
        "/recipes/informationBulk",
        {"ids": ",".join(str(i) for i in ids), "includeNutrition": "false"},
    )


def parse_search_item(item: dict) -> Candidate:
    used = item.get("usedIngredients", [])
    return Candidate(
        id=item["id"],
        title=item.get("title", ""),
        servings=1,
        image=item.get("image"),
        used=[i.get("name", "") for i in used],
        used_ids={i["id"] for i in used if i.get("id") is not None},
        missed=[
            RecipeIngredient(
                id=i.get("id"),
                name=i.get("name", ""),
                amount=i.get("amount", 0) or 0,
                unit=i.get("unit", "") or "",
                aisle=i.get("aisle", "") or "",
            )
            for i in item.get("missedIngredients", [])
        ],
    )


def add_details(candidate: Candidate, info: dict) -> Candidate:
    candidate.servings = info.get("servings") or 1
    candidate.image = info.get("image") or candidate.image
    candidate.ready_in_minutes = info.get("readyInMinutes") or None
    candidate.source_url = info.get("sourceUrl") or info.get("spoonacularSourceUrl") or None

    for ingredient in info.get("extendedIngredients", []):
        metric = (ingredient.get("measures") or {}).get("metric") or {}
        candidate.ingredients.append(
            RecipeIngredient(
                id=ingredient.get("id"),
                name=ingredient.get("nameClean") or ingredient.get("name", ""),
                amount=metric.get("amount", ingredient.get("amount", 0)) or 0,
                unit=metric.get("unitShort", ingredient.get("unit", "")) or "",
                aisle=ingredient.get("aisle", "") or "",
            )
        )

    for block in info.get("analyzedInstructions", []):
        for step in block.get("steps", []):
            text = (step.get("step") or "").strip()
            if text:
                candidate.steps.append(text)
            for equipment in step.get("equipment", []):
                appliance = map_equipment(equipment.get("name", ""))
                if appliance:
                    candidate.appliances.add(appliance)
    return candidate


def misses_only_pantry(candidate: Candidate) -> bool:
    """Cheap first check on the search result, before we spend quota on details."""
    return all(is_pantry(m.name, m.aisle) for m in candidate.missed)


async def find_candidates(groceries: list[str]) -> list[Candidate]:
    """Search, keep recipes that only miss pantry basics, then load their details.

    The result is not final: services/filters.py checks every recipe again in full.
    """
    async with httpx.AsyncClient(timeout=settings.request_timeout_s) as client:
        found = [parse_search_item(item) for item in await find_by_ingredients(client, groceries)]
        found = [c for c in found if c.used and misses_only_pantry(c)][:MAX_DETAILS]
        if not found:
            return []

        details = {
            info.get("id"): info for info in await information_bulk(client, [c.id for c in found])
        }

    return [add_details(c, details[c.id]) for c in found if c.id in details]
