from app.models import GenerateRequest, Ingredient
from app.services.filters import select_recipes
from app.services.spoonacular import Candidate

ALL_APPLIANCES = ["stove", "oven", "microwave", "pan", "pot", "blender"]


def candidate(id, used, appliances=(), ingredients=(), servings=1):
    return Candidate(
        id=id,
        title=f"Recipe {id}",
        servings=servings,
        used=list(used),
        ingredients=[Ingredient(name=n, amount=a, unit=u) for n, a, u in ingredients],
        appliances=set(appliances),
    )


def request(groceries, appliances=ALL_APPLIANCES, servings=1):
    return GenerateRequest(groceries=groceries, appliances=appliances, servings=servings)


def test_drops_recipe_needing_unselected_appliance():  # FR-12
    req = request([{"name": "egg"}], appliances=["pan"])
    result = select_recipes([candidate(1, ["egg"], {"oven"}), candidate(2, ["egg"], {"pan"})], req)
    assert [r.id for r in result] == [2]


def test_drops_recipe_without_flagged_grocery():  # FR-13
    req = request([{"name": "egg"}, {"name": "spinach", "flagged": True}])
    result = select_recipes([candidate(1, ["eggs"]), candidate(2, ["egg", "spinach"])], req)
    assert [r.id for r in result] == [2]


def test_without_flags_all_recipes_stay():  # FR-13 does not apply
    req = request([{"name": "egg"}])
    assert len(select_recipes([candidate(1, ["egg"]), candidate(2, ["egg"])], req)) == 2


def test_sorts_by_flagged_count_and_keeps_three():  # FR-21, FR-28
    req = request(
        [{"name": "egg", "flagged": True}, {"name": "tomato", "flagged": True}, {"name": "rice"}]
    )
    candidates = [
        candidate(1, ["egg"]),
        candidate(2, ["eggs", "tomatoes"]),
        candidate(3, ["tomato"]),
        candidate(4, ["egg", "tomato", "rice"]),
    ]
    result = select_recipes(candidates, req)
    assert [r.id for r in result][:2] in ([2, 4], [4, 2])
    assert len(result) == 3
    assert result[0].flagged_count == 2


def test_drops_recipe_needing_more_than_entered_for_servings():  # FR-20, FR-26
    req = request([{"name": "rice", "quantity": 0.3, "unit": "kg"}], servings=2)
    small = candidate(1, ["rice"], ingredients=[("rice", 100, "g")])  # 200 g for 2 servings
    big = candidate(2, ["rice"], ingredients=[("rice", 200, "g")])  # 400 g for 2 servings
    assert [r.id for r in select_recipes([small, big], req)] == [1]


def test_scales_amounts_to_chosen_servings():
    req = request([{"name": "rice"}], servings=3)
    result = select_recipes(
        [candidate(1, ["rice"], ingredients=[("rice", 200, "g")], servings=2)], req
    )
    assert result[0].ingredients[0].amount == 300
    assert result[0].servings == 3
