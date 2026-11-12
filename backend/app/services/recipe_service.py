"""Turns checked candidates into the answer the page shows: recipes plus one message."""

from app.models import GenerateRequest, GenerateResponse
from app.services.filters import select_recipes
from app.services.spoonacular import Candidate

NOT_AVAILABLE = "Recipes can’t be loaded right now. Try again in a minute."  # FR-34
NO_RECIPE = "No recipe uses only these ingredients. Add one or two more and try again."  # FR-35
NO_FLAGGED_RECIPE = (
    "No recipe uses the ingredients you marked as use first. "
    "Unmark them or add one or two more ingredients."
)  # FR-13 + FR-35
FEWER = {
    1: "One recipe works with exactly what you have.",
    2: "Two recipes work with exactly what you have.",
}  # FR-19


def build_response(candidates: list[Candidate], request: GenerateRequest) -> GenerateResponse:
    recipes = select_recipes(candidates, request)

    if recipes:
        return GenerateResponse(recipes=recipes, message=FEWER.get(len(recipes)))

    # Nothing left. Say whether the "use first" marks are the reason.
    if any(g.flagged for g in request.groceries):
        unflagged = request.model_copy(
            update={
                "groceries": [g.model_copy(update={"flagged": False}) for g in request.groceries]
            }
        )
        if select_recipes(candidates, unflagged):
            return GenerateResponse(recipes=[], message=NO_FLAGGED_RECIPE)
    return GenerateResponse(recipes=[], message=NO_RECIPE)
