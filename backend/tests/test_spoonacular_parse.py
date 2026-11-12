from app.services.spoonacular import (
    add_details,
    map_equipment,
    misses_only_pantry,
    parse_search_item,
)
from tests import fake_spoonacular as fake


def parsed(recipe_id, groceries):
    item = next(i for i in fake.find_by_ingredients(groceries) if i["id"] == recipe_id)
    return parse_search_item(item)


def test_parse_search_item():
    c = parsed(101, ["eggs", "spinach"])
    assert c.used == ["egg", "spinach"]
    assert c.used_ids == {1123, 10011457}
    assert [m.name for m in c.missed] == ["tomato", "butter", "salt", "black pepper"]


def test_misses_only_pantry():
    assert not misses_only_pantry(parsed(101, ["eggs", "spinach"]))  # tomato is missing
    assert misses_only_pantry(parsed(101, ["eggs", "spinach", "tomatoes"]))
    assert not misses_only_pantry(parsed(102, ["eggs", "rice"]))  # soy sauce is no basic


def test_add_details_reads_amounts_steps_and_equipment():
    c = add_details(parsed(104, ["rice"]), fake.information_bulk([104])[0])
    assert c.servings == 4
    assert c.ready_in_minutes == 45
    assert c.source_url == "https://example.com/recipes/104"
    assert c.image.endswith("104-556x370.jpg")
    assert (c.ingredients[0].name, c.ingredients[0].amount, c.ingredients[0].unit) == (
        "rice", 300, "g",
    )  # fmt: skip
    assert len(c.steps) == 3
    assert c.appliances == {"pot", "oven"}  # bowl is ignored, baking dish means oven


def test_map_equipment():
    assert map_equipment("Oven") == "oven"
    assert map_equipment("baking pan") == "oven"
    assert map_equipment("sauce pan") == "pot"
    assert map_equipment("dutch oven") == "pot"
    assert map_equipment("potato masher") is None
    assert map_equipment("knife") is None
