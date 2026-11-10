"""POST /api/generate: returns up to three valid recipes."""

import logging

from fastapi import APIRouter

from app.models import GenerateRequest, GenerateResponse
from app.services import spoonacular
from app.services.filters import MAX_RECIPES, select_recipes

router = APIRouter(tags=["recipes"])
log = logging.getLogger(__name__)

NOT_AVAILABLE = "Recipes can’t be loaded right now. Try again in a minute."  # FR-34
NO_RECIPE = "No recipe works with only these ingredients. Add a few more and try again."  # FR-35
FEWER = {
    1: "Only one recipe works with exactly what you have.",
    2: "Only two recipes work with exactly what you have.",
}  # FR-19


@router.post("/generate", response_model=GenerateResponse)
async def generate(request: GenerateRequest) -> GenerateResponse:
    # Later (open): typo/synonym/German names FR-23/24/46, German recipes FR-47
    try:
        candidates = await spoonacular.find_candidates(
            [g.name for g in request.groceries],
            [b.value for b in request.basics],
        )
    except spoonacular.SpoonacularError as error:
        log.warning("Spoonacular request failed: %s", error)
        return GenerateResponse(recipes=[], message=NOT_AVAILABLE)

    recipes = select_recipes(candidates, request)

    if not recipes:
        return GenerateResponse(recipes=[], message=NO_RECIPE)
    if len(recipes) < MAX_RECIPES:
        return GenerateResponse(recipes=recipes, message=FEWER[len(recipes)])
    return GenerateResponse(recipes=recipes)
