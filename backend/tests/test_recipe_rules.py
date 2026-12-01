"""The recipe rules: which recipes must be kept and which dropped (test plan T-11 to T-29).

Unit tests of `check()`, the function that decides whether a recipe written by the AI
may be shown. A fake recipe goes in, and the test reads whether it was kept or dropped.
Every expected result comes from the SRD, not from the code (Lecture 6).
"""

import pytest

from app.models import AIRequest
from app.services import ai_recipe

PLENTY = {"eggs": (12, "piece")}  # a name alone means: more than any recipe needs


def fridge(*groceries, flagged=(), appliances=None):
    """What the user entered: groceries (name, or name with amount), flags and appliances."""
    items = []
    for g in groceries:
        name, quantity, unit = g if isinstance(g, tuple) else (g, *PLENTY.get(g, (2, "kg")))
        items.append({"name": name, "quantity": quantity, "unit": unit, "flagged": name in flagged})
    return AIRequest(groceries=items, appliances=appliances)


def recipe(*ingredients, appliances=()):
    """A recipe the fake AI wrote: (name, amount, unit) per ingredient."""
    return {
        "title": "Test dish",
        "ingredients": [{"name": n, "amount": a, "unit": u} for n, a, u in ingredients],
        "steps": ["Cook everything."],
        "appliances": list(appliances),
    }


def is_kept(the_recipe, the_fridge):
    """True if the app keeps the recipe, False if it drops it."""
    return ai_recipe.check(the_recipe, the_fridge).ok


# --- T-11: an ingredient the user does not have (FR-11) --------------------------------------


def test_t11_recipe_with_missing_ingredient_is_dropped():  # FR-11
    the_fridge = fridge("eggs", "rice")
    with_chicken = recipe(("eggs", 2, "piece"), ("rice", 200, "g"), ("chicken", 150, "g"))
    assert not is_kept(with_chicken, the_fridge)


# --- T-29: the amount of a basic does not matter (FR-29) -------------------------------------


def test_t29_lots_of_a_basic_is_kept():  # FR-29
    the_fridge = fridge("eggs", "rice")
    lots_of_salt = recipe(("eggs", 2, "piece"), ("rice", 200, "g"), ("salt", 500, "g"))
    assert is_kept(lots_of_salt, the_fridge)


# --- D-8: the selected basic "dried herbs & spices" must count as a basic -------------------
# Found in the system test of 23 Nov 2026. The ninth basic comes from docs/CHANGES_1.2.md
# (FR-2 as changed by the team); the page lists it, but its own name is not recognised.


@pytest.mark.parametrize("herb", ["dried herbs and spices", "oregano", "dried chili peppers"])
def test_d8_selected_dried_herbs_are_a_basic(herb):  # FR-2, FR-29
    the_fridge = fridge("eggs", "rice")
    with_herbs = recipe(("eggs", 2, "piece"), ("rice", 200, "g"), (herb, 1, "g"))
    assert is_kept(with_herbs, the_fridge)


# --- T-13: at least one flagged grocery (FR-13) ----------------------------------------------


def test_t13_recipe_with_one_of_two_flagged_is_kept():  # FR-13
    the_fridge = fridge("eggs", "spinach", "tomato", flagged=("spinach", "tomato"))
    spinach_only = recipe(("eggs", 2, "piece"), ("spinach", 100, "g"))
    assert is_kept(spinach_only, the_fridge)


def test_t13_recipe_with_no_flagged_grocery_is_dropped():  # FR-13
    the_fridge = fridge("eggs", "rice", "spinach", "tomato", flagged=("spinach", "tomato"))
    neither = recipe(("eggs", 2, "piece"), ("rice", 200, "g"))
    assert not is_kept(neither, the_fridge)


# --- T-15/T-16: a recipe must have ingredients and steps (FR-15, FR-16) ----------------------
# Added after mutation testing: switching this check off (mutant M-8) passed every test before.


def test_t16_recipe_without_steps_is_dropped():  # FR-16
    the_fridge = fridge("eggs", "rice")
    no_steps = recipe(("eggs", 2, "piece"), ("rice", 200, "g"))
    no_steps["steps"] = []
    assert not is_kept(no_steps, the_fridge)


def test_t15_recipe_without_ingredients_is_dropped():  # FR-15
    the_fridge = fridge("eggs", "rice")
    no_ingredients = recipe()
    assert not is_kept(no_ingredients, the_fridge)


# --- T-21: recipes with more flagged groceries come first (FR-21) ---------------------------
# The backend counts the flagged groceries each recipe uses; the page sorts the cards by that
# number (frontend/script.js, highest first). A wrong count would give a wrong order.


def flagged_count(the_recipe, the_fridge):
    result = ai_recipe.check(the_recipe, the_fridge)
    return ai_recipe.to_recipe(the_recipe, the_fridge, result).flagged_count


def test_t21_recipe_with_more_flagged_groceries_ranks_higher():  # FR-21
    the_fridge = fridge("eggs", "spinach", "tomato", flagged=("spinach", "tomato"))
    both = recipe(("eggs", 2, "piece"), ("spinach", 100, "g"), ("tomato", 100, "g"))
    one = recipe(("eggs", 2, "piece"), ("spinach", 100, "g"))
    assert flagged_count(both, the_fridge) == 2
    assert flagged_count(one, the_fridge) == 1


# --- T-12: an appliance the user does not have (FR-12) ---------------------------------------


def test_t12_recipe_needing_missing_appliance_is_dropped():  # FR-12
    the_fridge = fridge("eggs", "rice", appliances=["pan"])
    needs_oven = recipe(("eggs", 2, "piece"), ("rice", 200, "g"), appliances=["oven"])
    assert not is_kept(needs_oven, the_fridge)


# --- T-20: more of a grocery than the user has (FR-20) ---------------------------------------


def test_t20_recipe_needing_more_than_entered_is_dropped():  # FR-20
    the_fridge = fridge(("eggs", 2, "piece"), ("rice", 500, "g"))
    four_eggs = recipe(("eggs", 4, "piece"), ("rice", 200, "g"))
    assert not is_kept(four_eggs, the_fridge)


# --- Defects from the 20-input system test with qwen2.5:7b (28 Nov 2026) ---------------------
# docs/system_tests/server_log.txt shows the reasons. Marked xfail(strict=True) so CI stays
# green; once a defect is fixed its test turns red as a reminder to remove the marker.


@pytest.mark.xfail(strict=True, reason="D-13 open: basic pepper is taken for the bell pepper")
def test_d13_basic_pepper_is_not_the_users_bell_pepper():  # FR-29, FR-45
    the_fridge = fridge(("bell pepper", 2, "piece"), ("couscous", 300, "g"))
    with_black_pepper = recipe(
        ("bell pepper", 1, "piece"), ("couscous", 150, "g"), ("pepper", 1, "g")
    )
    assert is_kept(with_black_pepper, the_fridge)


@pytest.mark.xfail(strict=True, reason="D-11 open: planning checks only the oven")
def test_d11_no_pan_means_no_pan_dishes_are_planned():  # FR-12, FR-27
    from tests.test_ai_recipe import ideas

    the_fridge = fridge("potatoes", "eggs", "cheese", appliances=["stove", "oven"])
    planned = ideas(
        ("Cheesy Potato Pancake", "pan dish"),
        ("Cheesy Potato Bake", "bake"),
        ("Potato Stir-Fry", "skillet dish"),
        needs=("potatoes", "eggs", "cheese"),
    )
    assert ai_recipe.pick_ideas(planned, the_fridge).ideas == ["Cheesy Potato Bake"]

