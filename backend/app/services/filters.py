"""Deterministic recipe checks. No API calls in here, so it is easy to test (NFR-1/2)."""

from app.models import GenerateRequest, Recipe
from app.services.names import names_match
from app.services.spoonacular import Candidate
from app.services.units import TO_BASE, to_base

MAX_RECIPES = 3  # FR-14


def _too_much(candidate: Candidate, request: GenerateRequest) -> bool:
    """FR-20/26: recipe needs more of a grocery than entered, for the chosen servings."""
    factor = request.servings / max(candidate.servings, 1)
    for grocery in request.groceries:
        if grocery.quantity is None or grocery.unit is None or grocery.unit.value not in TO_BASE:
            continue  # no quantity yet, or "piece" (FR-45 still open)
        have, have_unit = to_base(grocery.quantity, grocery.unit.value)
        for ingredient in candidate.ingredients:
            unit = ingredient.unit.lower()
            if unit not in TO_BASE or not names_match(grocery.name, ingredient.name):
                continue
            need, need_unit = to_base(ingredient.amount * factor, unit)
            if need_unit == have_unit and need > have:
                return True
    return False


def _to_recipe(candidate: Candidate, request: GenerateRequest, flagged_count: int) -> Recipe:
    factor = request.servings / max(candidate.servings, 1)
    return Recipe(
        id=candidate.id,
        title=candidate.title,
        servings=request.servings,
        ingredients=[
            i.model_copy(update={"amount": round(i.amount * factor, 1)})
            for i in candidate.ingredients
        ],
        steps=candidate.steps,
        appliances=sorted(candidate.appliances),
        flagged_count=flagged_count,
        image_url=candidate.image,
    )


def select_recipes(candidates: list[Candidate], request: GenerateRequest) -> list[Recipe]:
    """Drop invalid recipes, sort by flagged groceries, return at most three.

    FR-11 missing ingredient (checked in spoonacular.find_candidates), FR-12 missing appliance,
    FR-13 no flagged grocery, FR-20/26 too much of a grocery, FR-29 basics ignored,
    FR-21/28 sort and pick the best three.
    """
    selected_appliances = {a.value for a in request.appliances}
    flagged = [g.name for g in request.groceries if g.flagged]

    valid: list[tuple[int, Candidate]] = []
    for candidate in candidates:
        if not candidate.appliances <= selected_appliances:  # FR-12
            continue
        flagged_count = sum(any(names_match(f, used) for used in candidate.used) for f in flagged)
        if flagged and flagged_count == 0:  # FR-13
            continue
        if _too_much(candidate, request):  # FR-20/26
            continue
        valid.append((flagged_count, candidate))

    valid.sort(key=lambda pair: pair[0], reverse=True)  # FR-21, stable
    return [_to_recipe(c, request, n) for n, c in valid[:MAX_RECIPES]]
