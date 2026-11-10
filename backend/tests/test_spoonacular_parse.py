from app.services.spoonacular import add_details, map_equipment, parse_search_item

SEARCH_ITEM = {
    "id": 1,
    "title": "Tomato Omelette",
    "image": "https://img.spoonacular.com/recipes/1-312x231.jpg",
    "usedIngredients": [{"name": "eggs"}, {"name": "tomato"}],
    "missedIngredients": [{"name": "butter"}],
}

INFO = {
    "id": 1,
    "servings": 2,
    "image": "https://img.spoonacular.com/recipes/1-556x370.jpg",
    "extendedIngredients": [
        {
            "name": "eggs",
            "nameClean": "egg",
            "amount": 4,
            "unit": "",
            "measures": {"metric": {"amount": 4, "unitShort": ""}},
        },
        {
            "name": "tomato",
            "amount": 1,
            "unit": "cup",
            "measures": {"metric": {"amount": 180, "unitShort": "g"}},
        },
    ],
    "analyzedInstructions": [
        {
            "steps": [
                {"step": "Whisk the eggs.", "equipment": [{"name": "whisk"}, {"name": "bowl"}]},
                {"step": "Fry everything.", "equipment": [{"name": "frying pan"}]},
            ]
        }
    ],
}


def test_parse_search_item():
    c = parse_search_item(SEARCH_ITEM)
    assert c.id == 1
    assert c.used == ["eggs", "tomato"]
    assert c.missed == ["butter"]


def test_add_details_uses_metric_and_maps_equipment():
    c = add_details(parse_search_item(SEARCH_ITEM), INFO)
    assert c.servings == 2
    assert c.image.endswith("556x370.jpg")
    assert [(i.name, i.amount, i.unit) for i in c.ingredients] == [
        ("egg", 4, ""),
        ("tomato", 180, "g"),
    ]
    assert c.steps == ["Whisk the eggs.", "Fry everything."]
    assert c.appliances == {"pan"}  # whisk and bowl are ignored


def test_map_equipment():
    assert map_equipment("Oven") == "oven"
    assert map_equipment("baking pan") == "oven"
    assert map_equipment("sauce pan") == "pot"
    assert map_equipment("dutch oven") == "pot"
    assert map_equipment("potato masher") is None
    assert map_equipment("knife") is None
