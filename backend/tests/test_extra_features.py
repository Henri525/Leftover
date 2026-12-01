"""Extra features the team adopts into SRD 2.0 as FR-53 and following (DECIDE-6).

Their FR numbers are not written yet, so each test names the feature. The expected results
come from the feature as the team describes it (docs/SRD_2.0_status.md, list V-11, and the
diet text the app gives the AI). These tests also close two gaps that mutation testing found:
M-5 (low-carb limit) survived, and M-2 (at least 2 groceries) was only caught through the
prompt text, not through the check itself.
"""

from app.services import ai_recipe
from tests.test_ai_recipe import answer, request


def is_kept(the_recipe, the_fridge):
    return ai_recipe.check(the_recipe, the_fridge).ok


# --- "at least 2 groceries per recipe" ------------------------------------------------------


def test_recipe_must_use_at_least_two_of_the_users_groceries():
    the_fridge = request("eggs", "rice", "spinach")
    only_eggs = answer("Boiled Eggs", ("eggs", 2, "piece"), ("salt", 1, "g"))
    eggs_and_rice = answer("Egg Rice", ("eggs", 2, "piece"), ("rice", 200, "g"))
    assert not is_kept(only_eggs, the_fridge)
    assert is_kept(eggs_and_rice, the_fridge)


def test_with_one_grocery_entered_one_is_enough():  # boundary of the same rule
    assert is_kept(answer("Boiled Eggs", ("eggs", 2, "piece")), request("eggs"))


# --- diets: "low-carb: at most 35 g carbs per serving" --------------------------------------


def test_low_carb_drops_recipes_over_35_g_carbs():  # closes M-5
    the_fridge = request("eggs", "rice", diets=["low-carb"])
    recipe = ("Egg Rice", ("eggs", 3, "piece"), ("rice", 50, "g"))
    assert is_kept(answer(*recipe, carbs=35), the_fridge)  # boundary: exactly the limit
    assert not is_kept(answer(*recipe, carbs=36), the_fridge)
    assert not is_kept(answer(*recipe, carbs=100), the_fridge)
