"""Turns checked candidates into the answer the page shows: recipes plus one message."""

from app.models import GenerateRequest, GenerateResponse
from app.services.filters import select_recipes
from app.services.spoonacular import Candidate

# FR-34: short notices when the recipe API cannot be used, by SpoonacularError.reason
FAILURES = {
    "unavailable": "The recipe service did not answer. Try again in a minute.",
    "quota": "Today’s recipe limit is used up. Try again tomorrow.",
    "no_key": "The server has no Spoonacular API key. Add it to the .env file and restart.",
    "bad_key": "Spoonacular rejected the server’s API key. Check the key in the .env file.",
}
NO_RECIPE = "No recipe uses only these ingredients. Add one or two more and try again."  # FR-35
NO_FLAGGED_RECIPE = (
    "No recipe uses the ingredients you marked as use first. "
    "Unmark them or add one or two more ingredients."
)  # FR-13 + FR-35
FEWER = {
    1: "One recipe works with exactly what you have.",
    2: "Two recipes work with exactly what you have.",
}  # FR-19


def failure_response(reason: str) -> GenerateResponse:
    message = FAILURES.get(reason, FAILURES["unavailable"])
    return GenerateResponse(recipes=[], message=message, failed=True)


def build_response(
    candidates: list[Candidate], request: GenerateRequest, blockers: list[str] | None = None
) -> GenerateResponse:
    recipes = select_recipes(candidates, request)
    also_need = list(blockers or [])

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
    return GenerateResponse(recipes=[], message=NO_RECIPE, also_need=also_need)
