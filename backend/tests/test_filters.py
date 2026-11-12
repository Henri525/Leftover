"""The rules of the SRD, tested end to end on Spoonacular-shaped data."""

from app.models import GenerateRequest
from app.services.filters import select_recipes, unlisted_in_steps, uses_only_available
from app.services.names import names_match
from app.services.recipe_service import NO_FLAGGED_RECIPE, NO_RECIPE, build_response
from tests import fake_spoonacular as fake


def request(*groceries, flagged=(), **kwargs):
    return GenerateRequest(
        groceries=[{"name": g, "flagged": g in flagged} for g in groceries], **kwargs
    )


def generate(*groceries, flagged=(), **kwargs):
    req = request(*groceries, flagged=flagged, **kwargs)
    search = fake.search_for(list(groceries))
    return build_response(search.candidates, req, search.blockers)


def titles(response):
    return [r.title for r in response.recipes]


def test_never_more_than_three_recipes():  # FR-14
    response = generate("eggs", "spinach", "rice", "tomatoes", "cheese")
    assert len(response.recipes) == 3
    assert response.message is None


def test_every_ingredient_is_on_the_list_or_a_pantry_basic():  # FR-11
    groceries = ["eggs", "spinach", "rice", "tomatoes", "cheese"]
    response = generate(*groceries)
    for recipe in response.recipes:
        for ingredient in recipe.ingredients:
            on_list = any(names_match(g, ingredient.name) for g in groceries)
            assert on_list != ingredient.pantry, (recipe.title, ingredient.name)


def test_recipes_with_a_missing_grocery_are_dropped():  # FR-11
    all_titles = titles(generate("eggs", "rice"))
    assert "Egg Fried Rice" not in all_titles  # needs soy sauce
    assert all_titles == ["Rice Bowl with Fried Egg"]


def test_missing_grocery_becomes_available_when_added():
    assert "Egg Fried Rice" in titles(generate("eggs", "rice", "soy sauce"))


def test_fresh_herbs_are_not_assumed():  # only dried spices are pantry
    assert titles(generate("tomatoes")) == []
    assert "Tomato Basil Salad" in titles(generate("tomatoes", "fresh basil"))


def test_details_are_checked_again_even_if_the_search_looked_fine():  # NFR-1
    candidate = fake.candidates_for(["eggs", "rice"])[0]
    assert uses_only_available(candidate)
    extra = candidate.ingredients[0].__class__(id=999, name="bacon", amount=2, unit="slices")
    candidate.ingredients.append(extra)
    assert not uses_only_available(candidate)
    assert select_recipes([candidate], request("eggs", "rice")) == []


def test_recipe_with_incomplete_ingredient_list_is_dropped():  # FR-11, NFR-1
    # The cupcakes list only eggs, milk, oil and vanilla, but the steps
    # also mention cake mix, a chocolate egg and frosting.
    assert titles(generate("eggs", "milk")) == ["Baked Custard"]


def test_steps_may_mention_listed_ingredients_basics_and_the_mixture():
    custard = next(c for c in fake.candidates_for(["eggs", "milk"]) if c.id == 111)
    assert unlisted_in_steps(custard) == []
    cupcakes = next(c for c in fake.candidates_for(["eggs", "milk"]) if c.id == 110)
    assert unlisted_in_steps(cupcakes) == ["cake mix", "chocolate egg", "frosting"]


def test_recipe_without_steps_is_dropped():  # FR-16
    candidate = fake.candidates_for(["eggs", "rice"])[0]
    candidate.steps = []
    assert select_recipes([candidate], request("eggs", "rice")) == []


def test_flagged_groceries_come_first_and_must_be_used():  # FR-13, FR-21
    response = generate("eggs", "spinach", "rice", "tomatoes", "cheese", flagged=("spinach",))
    assert response.recipes
    assert all("spinach" in r.uses_flagged for r in response.recipes)
    counts = [r.flagged_count for r in response.recipes]
    assert counts == sorted(counts, reverse=True)


def test_message_when_flag_is_the_reason():  # FR-13 + FR-35
    response = generate("eggs", "rice", "spinach", flagged=("spinach",))
    assert response.recipes == []
    assert response.message == NO_FLAGGED_RECIPE


def test_message_when_nothing_works():  # FR-35
    response = generate("rice")
    assert response.recipes == []
    assert response.message == NO_RECIPE
    assert response.also_need  # says what recipes that come close also need
    assert "egg" in response.also_need


def test_message_when_fewer_than_three():  # FR-19
    response = generate("eggs", "rice")
    assert len(response.recipes) == 1
    assert response.message == "One recipe works with exactly what you have."


def test_only_selected_appliances():  # FR-12
    groceries = ("eggs", "spinach", "rice", "tomatoes", "cheese")
    with_pan_only = generate(*groceries, appliances=["pan"])
    assert with_pan_only.recipes
    assert all(set(r.appliances) <= {"pan"} for r in with_pan_only.recipes)
    assert generate(*groceries, appliances=[]).recipes == []


def test_amounts_are_scaled_to_the_servings():  # FR-26
    response = generate("eggs", "rice", servings=3)
    rice = next(i for i in response.recipes[0].ingredients if i.name == "rice")
    assert response.recipes[0].servings == 3
    assert rice.amount == 270  # 90 g for one serving


def test_not_more_than_the_entered_quantity():  # FR-20
    req = GenerateRequest(
        groceries=[{"name": "rice", "quantity": 50, "unit": "g"}, {"name": "eggs"}]
    )
    assert build_response(fake.candidates_for(["rice", "eggs"]), req).recipes == []
