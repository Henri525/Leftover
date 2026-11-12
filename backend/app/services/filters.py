"""Deterministic recipe checks. No API calls in here, so it is easy to test (NFR-1/2).

A recipe is only shown if every single ingredient is either one of the user's
groceries or a pantry basic. When in doubt the recipe is dropped.
"""

import logging

from app.models import GenerateRequest, Ingredient, Recipe
from app.services.names import names_match, same_name, step_mentions
from app.services.pantry import is_pantry
from app.services.spoonacular import Candidate, RecipeIngredient
from app.services.units import TO_BASE, to_base

MAX_RECIPES = 3  # FR-14

# Things a step may mention that the cook makes on the way, not groceries.
MADE_ON_THE_WAY = {"batter", "crust", "dough", "filling", "mixture"}
log = logging.getLogger(__name__)


def _is_users(ingredient: RecipeIngredient, candidate: Candidate) -> bool:
    """Spoonacular matched this ingredient to one of the user's groceries."""
    if ingredient.id is not None and ingredient.id in candidate.used_ids:
        return True
    return any(same_name(ingredient.name, used) for used in candidate.used)


def not_available(candidate: Candidate) -> list[str]:
    """Ingredients that are neither a grocery of the user nor a pantry basic."""
    return [
        i.name
        for i in candidate.ingredients + candidate.missed
        if not (_is_users(i, candidate) or is_pantry(i.name, i.aisle))
    ]


def unlisted_in_steps(candidate: Candidate) -> list[str]:
    """Ingredients the steps mention that are not in the recipe's own ingredient list.

    Catches recipes whose list is incomplete (a frosting, a topping, "cake mix").
    The list itself is checked by not_available(), so "is on the list" is enough here.
    """
    listed_ids = {i.id for i in candidate.ingredients if i.id is not None}
    unlisted = []
    for mentioned in candidate.step_ingredients:
        name = mentioned.name.strip().lower()
        if (
            not name
            or name in MADE_ON_THE_WAY
            or (mentioned.id is not None and mentioned.id in listed_ids)
            or any(step_mentions(name, i.name) for i in candidate.ingredients)
            or is_pantry(name)
        ):
            continue
        unlisted.append(name)
    return unlisted


def uses_only_available(candidate: Candidate) -> bool:
    """FR-11: every ingredient is a grocery of the user or a pantry basic."""
    if not candidate.ingredients:
        return False  # no ingredient list, nothing we could verify
    return not not_available(candidate) and not unlisted_in_steps(candidate)


def _drop_reason(candidate: Candidate, request: GenerateRequest) -> str | None:
    allowed = None if request.appliances is None else {a.value for a in request.appliances}
    if not candidate.used:
        return "uses nothing from the list"
    if not candidate.steps:  # FR-16
        return "has no steps"
    if not candidate.ingredients:
        return "has no ingredient list"
    if missing := not_available(candidate):  # FR-11
        return f"also needs {', '.join(sorted(set(missing)))}"
    if unlisted := unlisted_in_steps(candidate):  # FR-11, incomplete ingredient list
        return f"steps also mention {', '.join(sorted(set(unlisted)))}"
    if allowed is not None and not candidate.appliances <= allowed:  # FR-12
        return f"needs {', '.join(sorted(candidate.appliances - allowed))}"
    if _too_much(candidate, request):  # FR-20/26
        return "needs more than the entered quantity"
    return None


def _too_much(candidate: Candidate, request: GenerateRequest) -> bool:
    """FR-20/26: recipe needs more of a grocery than entered, for the chosen servings."""
    factor = request.servings / max(candidate.servings, 1)
    for grocery in request.groceries:
        if grocery.quantity is None or grocery.unit is None or grocery.unit.value not in TO_BASE:
            continue  # no quantity given, or "piece" (FR-45 still open)
        have, have_unit = to_base(grocery.quantity, grocery.unit.value)
        for ingredient in candidate.ingredients:
            unit = ingredient.unit.lower()
            if unit not in TO_BASE or not names_match(grocery.name, ingredient.name):
                continue
            need, need_unit = to_base(ingredient.amount * factor, unit)
            if need_unit == have_unit and need > have:
                return True
    return False


def _used_groceries(candidate: Candidate, request: GenerateRequest) -> list[str]:
    """Which of the user's groceries the recipe uses, in the order the user entered them."""
    return [
        g.name for g in request.groceries if any(names_match(g.name, u) for u in candidate.used)
    ]


def _to_recipe(candidate: Candidate, request: GenerateRequest, uses: list[str]) -> Recipe:
    factor = request.servings / max(candidate.servings, 1)
    flagged = {g.name for g in request.groceries if g.flagged}
    uses_flagged = [name for name in uses if name in flagged]
    return Recipe(
        id=candidate.id,
        title=candidate.title,
        servings=request.servings,
        ingredients=[
            Ingredient(
                name=i.name,
                amount=round(i.amount * factor, 1),
                unit=i.unit,
                pantry=not _is_users(i, candidate),
            )
            for i in candidate.ingredients
        ],
        steps=candidate.steps,
        appliances=sorted(candidate.appliances),
        uses=uses,
        uses_flagged=uses_flagged,
        flagged_count=len(uses_flagged),
        ready_in_minutes=candidate.ready_in_minutes,
        image_url=candidate.image,
        source_url=candidate.source_url,
    )


def select_recipes(candidates: list[Candidate], request: GenerateRequest) -> list[Recipe]:
    """Drop invalid recipes, rank the rest, return at most three.

    FR-11 only available ingredients, FR-12 only selected appliances, FR-13 at least one
    flagged grocery, FR-16 has steps, FR-20/26 not more than entered, FR-29 basics unchecked,
    FR-21/28 flagged groceries first, then the recipes that use up the most groceries.
    """
    any_flagged = any(g.flagged for g in request.groceries)

    valid: list[tuple[Recipe, Candidate]] = []
    seen: set[int] = set()
    for candidate in candidates:
        if candidate.id in seen:
            continue
        seen.add(candidate.id)

        reason = _drop_reason(candidate, request)
        if reason:
            log.info("Dropped '%s': %s", candidate.title, reason)
            continue

        recipe = _to_recipe(candidate, request, _used_groceries(candidate, request))
        if any_flagged and recipe.flagged_count == 0:  # FR-13
            log.info("Dropped '%s': uses no use-first grocery", candidate.title)
            continue
        valid.append((recipe, candidate))

    # Flagged groceries first, then more groceries used up; among equals the recipes
    # whose steps we could cross-check, then Spoonacular's quality score.
    valid.sort(
        key=lambda pair: (
            pair[0].flagged_count,
            len(pair[0].uses),
            pair[1].analysed,
            pair[1].score,
        ),
        reverse=True,
    )
    return [recipe for recipe, _ in valid[:MAX_RECIPES]]
