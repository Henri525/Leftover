from app.services.spoonacular import (
    add_details,
    appliances_in_text,
    map_equipment,
    misses_only_pantry,
    parse_search_item,
    split_search,
    steps_from_text,
)
from tests import fake_spoonacular as fake


def parsed(recipe_id, groceries):
    item = next(i for i in fake.find_by_ingredients(groceries) if i["id"] == recipe_id)
    return parse_search_item(item)


def test_parse_search_item():
    c = parsed(101, ["eggs", "spinach"])
    assert c.used == ["egg", "spinach"]
    assert c.used_ids == {1123, 10011457}
    assert [m.name for m in c.missed] == ["tomato", "butter"]  # salt, pepper: their pantry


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


def test_steps_from_html_list():
    text = "<ol><li>Boil the rice.</li><li>Fry the egg &amp; serve.</li></ol>"
    assert steps_from_text(text) == ["Boil the rice.", "Fry the egg & serve."]


def test_steps_from_one_paragraph():
    text = "Whisk the eggs. Heat 2 tbsp butter in a pan. Cook for 3 minutes."
    assert steps_from_text(text) == [
        "Whisk the eggs.",
        "Heat 2 tbsp butter in a pan.",
        "Cook for 3 minutes.",
    ]


def test_steps_from_numbered_lines():
    assert steps_from_text("1. Mix.\n2) Bake it.\nStep 3: Serve warm.") == [
        "Mix.", "Bake it.", "Serve warm.",
    ]  # fmt: skip
    assert steps_from_text("") == []


def test_appliances_in_text():
    assert appliances_in_text("Bake for 20 minutes, then blend until smooth.") == {
        "oven", "blender",
    }  # fmt: skip
    assert appliances_in_text("Peel the potatoes.") == set()


def test_text_instructions_are_used_when_no_analysed_steps():
    book = [dict(r, text_only=True) for r in fake.BOOK if r["id"] == 104]
    candidate = fake.candidates_for(["rice", "spinach", "cheese", "eggs"], book=book)[0]
    assert len(candidate.steps) == 3
    assert "oven" in candidate.appliances


def test_split_search_names_what_near_misses_need():
    found = [parse_search_item(i) for i in fake.find_by_ingredients(["eggs", "rice"])]
    kept, blockers = split_search(found)
    assert [c.id for c in kept] == [107]
    assert "soy sauce" in blockers  # Egg Fried Rice is one grocery away
