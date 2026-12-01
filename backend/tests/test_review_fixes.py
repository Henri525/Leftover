"""Regression tests for the seven bugs found in the code review of 1 December 2026.

Each test failed on the code before the fix. The recipe tests call the checks directly; the
whole-flow tests run generate() with a fake model, so they also cover the recipe the user sees.
"""

import asyncio
import os

import pytest

from app import config
from app.models import AIRequest
from app.services import ai_recipe
from app.services.names import names_match


def fridge(*groceries, flagged=(), **kwargs):
    """What the user entered; every grocery with plenty of it, eggs in pieces."""
    items = [
        {
            "name": name,
            "quantity": 6 if name == "eggs" else 1000,
            "unit": "piece" if name == "eggs" else "g",
            "flagged": name in flagged,
        }
        for name in groceries
    ]
    return AIRequest(groceries=items, **kwargs)


def recipe(*ingredients, steps=("Cook everything in a pan over medium heat.",), calories=400):
    """A recipe from the fake model: (name, amount, unit) per ingredient."""
    return {
        "title": "Test Dish",
        "ingredients": [{"name": n, "amount": a, "unit": u} for n, a, u in ingredients],
        "steps": [{"title": "", "text": text, "minutes": 5} for text in steps],
        "nutrition": {"calories": calories, "protein": 10, "fat": 10, "carbs": 30},
        "ready_in_minutes": 20,
        "appliances": [],
    }


EGG_RICE = (("eggs", 2, "piece"), ("rice", 100, "g"))


def generate(request, *answers):
    queue = list(answers)

    async def fake_chat(messages, schema=None):
        return queue.pop(0)

    original = ai_recipe._chat
    ai_recipe._chat = fake_chat
    try:
        return asyncio.run(ai_recipe.generate(request))
    finally:
        ai_recipe._chat = original


# --- 1. Gluten-free: a plant word does not cancel wheat ---------------------------------


@pytest.mark.parametrize("name", ["soy wheat noodles", "almond wheat bread"])
def test_1_explicit_wheat_breaks_gluten_free(name):
    the_fridge = fridge("eggs", name, diets=["gluten-free"])
    dish = recipe(("eggs", 2, "piece"), (name, 100, "g"))
    assert not ai_recipe.check(dish, the_fridge).ok


def test_1_rice_noodles_stay_gluten_free():
    the_fridge = fridge("eggs", "rice noodles", diets=["gluten-free"])
    dish = recipe(("eggs", 2, "piece"), ("rice noodles", 100, "g"))
    assert ai_recipe.check(dish, the_fridge).ok


# --- 2. The steps may not add what the user does not have --------------------------------


@pytest.mark.parametrize("diets", [[], ["vegetarian"]])
def test_2_step_that_adds_bacon_is_refused(diets):
    the_fridge = fridge("eggs", "rice", diets=diets)
    dish = recipe(*EGG_RICE, steps=("Fry the eggs in a pan.", "Stir in the bacon."))
    result = ai_recipe.check(dish, the_fridge)
    assert not result.ok
    assert "bacon" in " ".join(result.problems)


def test_2_step_with_the_listed_groceries_passes():
    the_fridge = fridge("eggs", "rice")
    dish = recipe(*EGG_RICE, steps=("Scramble the eggs in a pan.", "Fold the cooked rice into the eggs."))  # fmt: skip
    assert ai_recipe.check(dish, the_fridge).ok


def test_2_steps_may_name_selected_basics():
    the_fridge = fridge("eggs", "rice")
    steps = ("Heat the olive oil in a pan.", "Season with salt and pepper and dried oregano.")
    dish = recipe(*EGG_RICE, steps=steps)
    assert ai_recipe.check(dish, the_fridge).ok


def test_2_bacon_in_the_steps_does_not_reach_the_user():
    the_fridge = fridge("eggs", "rice", diets=["vegetarian"])
    dish = recipe(*EGG_RICE, steps=("Fry the eggs in a pan.", "Stir in the bacon."))
    response = generate(the_fridge, dish, dish)
    assert response.recipes == []


# --- 3. Different products that share a word ---------------------------------------------


@pytest.mark.parametrize(
    "have, needs",
    [("milk", "hazelnut milk"), ("milk", "oat milk"), ("bread", "garlic bread"),
     ("potato", "sweet potato"), ("butter", "peanut butter"), ("noodles", "rice noodles")],
)  # fmt: skip
def test_3_other_products_do_not_match(have, needs):
    assert not names_match(have, needs)


@pytest.mark.parametrize(
    "have, needs",
    [("egg", "eggs"), ("tomatoes", "cherry tomato"), ("cheese", "grated cheddar cheese"),
     ("spinach", "baby spinach"), ("rice", "cooked basmati rice"), ("oil", "olive oil")],
)  # fmt: skip
def test_3_kinds_of_the_same_food_still_match(have, needs):
    assert names_match(have, needs)


def test_3_hazelnut_milk_is_refused_with_only_milk():
    the_fridge = fridge("eggs", "milk")
    dish = recipe(("eggs", 2, "piece"), ("hazelnut milk", 200, "ml"))
    assert "hazelnut milk" in ai_recipe.check(dish, the_fridge).extras


# --- 4. Zero or negative amounts do not use a grocery --------------------------------------


@pytest.mark.parametrize("amount", [0, -2])
def test_4_no_eggs_is_no_use_of_flagged_eggs(amount):
    the_fridge = fridge("eggs", "rice", "spinach", flagged=("eggs",))
    dish = recipe(("eggs", amount, "piece"), ("rice", 100, "g"), ("spinach", 100, "g"))
    result = ai_recipe.check(dish, the_fridge)
    assert "eggs" not in result.uses
    assert not result.ok  # the flagged eggs are not really used


@pytest.mark.parametrize("amount", [0, -1])
def test_4_zero_amounts_do_not_count_towards_the_minimum(amount):
    the_fridge = fridge("eggs", "rice")
    dish = recipe(("eggs", 2, "piece"), ("rice", amount, "g"))
    assert not ai_recipe.check(dish, the_fridge).ok


def test_4_salt_to_taste_is_still_fine():
    the_fridge = fridge("eggs", "rice")
    dish = recipe(*EGG_RICE, ("salt", 0, ""), ("pepper", 0, "to taste"))
    assert ai_recipe.check(dish, the_fridge).ok


# --- 5. Blank steps -------------------------------------------------------------------------


def test_5_recipe_with_only_blank_steps_is_refused():
    the_fridge = fridge("eggs", "rice")
    dish = recipe(*EGG_RICE, steps=("   ", "\n\t"))
    assert not ai_recipe.check(dish, the_fridge).ok
    assert generate(the_fridge, dish, dish).recipes == []


def test_5_blank_steps_between_real_ones_are_dropped():
    the_fridge = fridge("eggs", "rice")
    dish = recipe(*EGG_RICE, steps=("Fry the eggs in a pan.", "  ", "Fold in the rice."))
    assert ai_recipe.check(dish, the_fridge).ok
    shown = generate(the_fridge, dish).recipes[0]
    assert shown.steps == ["Fry the eggs in a pan.", "Fold in the rice."]
    assert [s.text for s in shown.step_details] == shown.steps


# --- 6. Max calories is a hard cap ------------------------------------------------------------


@pytest.mark.parametrize("calories, ok", [(500, True), (501, False), (550, False)])
def test_6_calorie_cap_has_no_tolerance(calories, ok):
    the_fridge = fridge("eggs", "rice", max_calories=500)
    assert ai_recipe.check(recipe(*EGG_RICE, calories=calories), the_fridge).ok is ok


@pytest.mark.parametrize("calories", [None, "lots", True, -5, float("nan")])
def test_6_missing_estimate_is_not_within_the_cap(calories):
    the_fridge = fridge("eggs", "rice", max_calories=500)
    assert not ai_recipe.check(recipe(*EGG_RICE, calories=calories), the_fridge).ok


def test_6_no_cap_ignores_the_estimate():
    the_fridge = fridge("eggs", "rice")
    assert ai_recipe.check(recipe(*EGG_RICE, calories=None), the_fridge).ok


# --- 7. Optional .env -----------------------------------------------------------------------


def test_7_env_file_is_loaded_without_overriding(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text(
        "# comment\nLEFTOVER_TEST_OPTION=from-file\nexport LEFTOVER_TEST_QUOTED='a b'\n"
        "LEFTOVER_TEST_SET=from-file\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("LEFTOVER_TEST_OPTION", raising=False)
    monkeypatch.delenv("LEFTOVER_TEST_QUOTED", raising=False)
    monkeypatch.setenv("LEFTOVER_TEST_SET", "from-shell")
    config.load_env_file(env)
    assert os.environ["LEFTOVER_TEST_OPTION"] == "from-file"
    assert os.environ["LEFTOVER_TEST_QUOTED"] == "a b"
    assert os.environ["LEFTOVER_TEST_SET"] == "from-shell"  # the environment wins
    monkeypatch.delenv("LEFTOVER_TEST_OPTION")
    monkeypatch.delenv("LEFTOVER_TEST_QUOTED")


def test_7_missing_env_file_is_fine(tmp_path):
    config.load_env_file(tmp_path / "does-not-exist.env")  # no error
