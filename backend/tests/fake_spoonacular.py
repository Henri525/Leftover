"""A small stand-in for Spoonacular, used by the tests.

It answers in the same JSON shape as the two endpoints we call, built from a
handful of recipes, so the tests run the real parsing and filter code end to end.
"""

from app.services.names import names_match

DAIRY = "Milk, Eggs, Other Dairy"
SPICES = "Spices and Seasonings"
OIL = "Oil, Vinegar, Salad Dressing"

# (id, name, aisle)
EGG = (1123, "egg", DAIRY)
SPINACH = (10011457, "spinach", "Produce")
TOMATO = (11529, "tomato", "Produce")
RICE = (20444, "rice", "Pasta and Rice")
CHEESE = (1041009, "cheese", "Cheese")
BREAD = (18064, "bread", "Bakery/Bread")
ONION = (11282, "onion", "Produce")
GARLIC = (11215, "garlic", "Produce")
SOY_SAUCE = (16124, "soy sauce", "Ethnic Foods;Condiments")
FRESH_BASIL = (2044, "fresh basil", "Produce;Spices and Seasonings")
BUTTER = (1001, "butter", DAIRY)
SALT = (2047, "salt", SPICES)
PEPPER = (1002030, "black pepper", SPICES)
PAPRIKA = (2028, "paprika", SPICES)
CUMIN = (1002014, "ground cumin", SPICES)
NUTMEG = (2025, "nutmeg", SPICES)
OLIVE_OIL = (4053, "olive oil", OIL)
VEGETABLE_OIL = (4513, "vegetable oil", OIL)
BALSAMIC = (2069, "balsamic vinegar", OIL)
WATER = (14412, "water", "Beverages")
MILK = (1077, "milk", DAIRY)
SUGAR = (19335, "sugar", "Baking")
VANILLA = (2050, "vanilla extract", "Baking")


# What Spoonacular itself leaves out of "missing" with ignorePantry=true.
# Deliberately not the same as our own list in services/pantry.py.
THEIR_PANTRY = {"salt", "water", "flour", "sugar", "black pepper", "olive oil", "vegetable oil"}


def recipe(id, title, servings, minutes, ingredients, steps):
    return {
        "id": id,
        "title": title,
        "servings": servings,
        "minutes": minutes,
        "ingredients": ingredients,  # [(ingredient, metric amount, unit)]
        # [(text, [equipment names])] or [(text, [equipment names], [ingredients mentioned])]
        "steps": steps,
    }


BOOK = [
    recipe(
        101,
        "Spinach and Tomato Omelette",
        1,
        15,
        [
            (EGG, 3, ""),
            (SPINACH, 60, "g"),
            (TOMATO, 1, ""),
            (BUTTER, 10, "g"),
            (SALT, 1, "pinch"),
            (PEPPER, 1, "pinch"),
        ],
        [
            ("Whisk the eggs with salt and pepper.", ["whisk", "bowl"]),
            (
                "Melt the butter in a frying pan and wilt the spinach with the chopped tomato.",
                ["frying pan"],
            ),
            ("Pour in the eggs, cook until just set, then fold and serve.", ["frying pan"]),
        ],
    ),
    recipe(
        102,
        "Egg Fried Rice",
        2,
        20,
        [
            (RICE, 200, "g"),
            (EGG, 2, ""),
            (VEGETABLE_OIL, 1, "Tbsp"),
            (SOY_SAUCE, 2, "Tbsps"),
            (SALT, 1, "pinch"),
        ],
        [
            ("Fry the cooked rice in hot oil.", ["wok"]),
            ("Push the rice aside, scramble the eggs, mix and season with soy sauce.", ["wok"]),
        ],
    ),
    recipe(
        103,
        "One-Pot Tomato Rice",
        2,
        30,
        [
            (RICE, 180, "g"),
            (TOMATO, 3, ""),
            (OLIVE_OIL, 1, "Tbsp"),
            (PAPRIKA, 1, "tsp"),
            (SALT, 0.5, "tsp"),
            (WATER, 400, "ml"),
        ],
        [
            ("Soften the chopped tomatoes in olive oil with the paprika.", ["pot"]),
            ("Add rice, water and salt. Cover and simmer for 18 minutes.", ["pot"]),
            ("Rest for 5 minutes, fluff with a fork and serve.", []),
        ],
    ),
    recipe(
        104,
        "Cheesy Spinach Rice Bake",
        4,
        45,
        [
            (RICE, 300, "g"),
            (SPINACH, 200, "g"),
            (CHEESE, 150, "g"),
            (EGG, 2, ""),
            (BUTTER, 20, "g"),
            (NUTMEG, 1, "pinch"),
            (SALT, 0.5, "tsp"),
        ],
        [
            ("Cook the rice until almost tender.", ["pot"]),
            ("Mix rice, spinach, eggs and half the cheese. Season with nutmeg and salt.", ["bowl"]),
            ("Top with the remaining cheese and bake for 25 minutes.", ["baking dish", "oven"]),
        ],
    ),
    recipe(
        105,
        "Spinach Scramble on Toast",
        1,
        10,
        [
            (EGG, 2, ""),
            (SPINACH, 40, "g"),
            (BREAD, 2, "slices"),
            (BUTTER, 10, "g"),
            (SALT, 1, "pinch"),
        ],
        [
            ("Scramble the eggs with the spinach in butter.", ["frying pan"]),
            ("Serve on toasted bread.", ["toaster"]),
        ],
    ),
    recipe(
        106,
        "Classic Tomato Soup",
        4,
        40,
        [
            (TOMATO, 8, ""),
            (ONION, 1, ""),
            (GARLIC, 2, "cloves"),
            (OLIVE_OIL, 2, "Tbsps"),
            (WATER, 500, "ml"),
            (SALT, 1, "tsp"),
        ],
        [
            ("Sweat the onion and garlic in olive oil.", ["pot"]),
            ("Add tomatoes and water, simmer for 25 minutes and blend.", ["pot", "blender"]),
        ],
    ),
    recipe(
        107,
        "Rice Bowl with Fried Egg",
        1,
        20,
        [
            (RICE, 90, "g"),
            (EGG, 1, ""),
            (VEGETABLE_OIL, 1, "tsp"),
            (SALT, 1, "pinch"),
            (WATER, 200, "ml"),
        ],
        [
            ("Simmer the rice in salted water until tender.", ["sauce pan"]),
            ("Fry the egg in oil and serve it on the rice.", ["frying pan"]),
        ],
    ),
    recipe(
        108,
        "Eggs Poached in Spiced Tomatoes",
        2,
        25,
        [
            (EGG, 4, ""),
            (TOMATO, 4, ""),
            (OLIVE_OIL, 1, "Tbsp"),
            (CUMIN, 1, "tsp"),
            (PAPRIKA, 1, "tsp"),
            (SALT, 0.5, "tsp"),
        ],
        [
            (
                "Cook the chopped tomatoes with olive oil, cumin and paprika until thick.",
                ["skillet"],
            ),
            ("Make four wells, crack in the eggs, cover and cook for 6 minutes.", ["skillet"]),
        ],
    ),
    recipe(
        109,
        "Tomato Basil Salad",
        2,
        10,
        [
            (TOMATO, 4, ""),
            (FRESH_BASIL, 10, "g"),
            (OLIVE_OIL, 1, "Tbsp"),
            (BALSAMIC, 1, "tsp"),
            (SALT, 1, "pinch"),
        ],
        [("Slice the tomatoes, tear over the basil and dress with oil and vinegar.", [])],
    ),
    # Like many recipes on the web: the ingredient list is incomplete. Cake mix,
    # frosting and the chocolate egg only show up in the steps.
    recipe(
        110,
        "Frosted Cupcakes with a Hidden Chocolate Egg",
        6,
        35,
        [(EGG, 4, ""), (MILK, 240, "ml"), (VEGETABLE_OIL, 80, "ml"), (VANILLA, 1, "tsp")],
        [
            (
                "Beat the cake mix with milk, oil, vanilla and eggs.",
                ["bowl"],
                ["cake mix", "milk", "egg"],
            ),
            ("Bake in a muffin tin for 20 minutes.", ["oven", "muffin tin"], []),
            (
                "Push a chocolate egg into each cupcake and cover with frosting.",
                [],
                ["chocolate egg", "frosting"],
            ),
        ],
    ),
    recipe(
        111,
        "Baked Custard",
        4,
        45,
        [
            (EGG, 3, ""),
            (MILK, 500, "ml"),
            (SUGAR, 60, "g"),
            (VANILLA, 1, "tsp"),
            (NUTMEG, 1, "pinch"),
        ],
        [
            (
                "Whisk the eggs with sugar and vanilla, then stir in the warm milk.",
                ["whisk"],
                ["egg", "sugar", "vanilla", "milk"],
            ),
            (
                "Pour the mixture into ramekins, dust with nutmeg and bake for 35 minutes.",
                ["ramekin", "oven"],
                ["mixture", "ground nutmeg"],
            ),
        ],
    ),
]


def _ingredient(ingredient, amount, unit):
    id, name, aisle = ingredient
    return {"id": id, "name": name, "aisle": aisle, "amount": amount, "unit": unit}


def find_by_ingredients(groceries: list[str], number: int = 100, book=BOOK) -> list[dict]:
    """GET /recipes/findByIngredients with ranking=2 and ignorePantry=true."""
    results = []
    for r in book:
        used, missed = [], []
        for ingredient, amount, unit in r["ingredients"]:
            if any(names_match(g, ingredient[1]) for g in groceries):
                used.append(_ingredient(ingredient, amount, unit))
            elif ingredient[1] not in THEIR_PANTRY:
                missed.append(_ingredient(ingredient, amount, unit))
        if used:
            results.append(
                {
                    "id": r["id"],
                    "title": r["title"],
                    "image": f"https://img.spoonacular.com/recipes/{r['id']}-312x231.jpg",
                    "usedIngredientCount": len(used),
                    "missedIngredientCount": len(missed),
                    "usedIngredients": used,
                    "missedIngredients": missed,
                }
            )
    results.sort(key=lambda item: item["missedIngredientCount"])
    return results[:number]


def information_bulk(ids: list[int], book=BOOK) -> list[dict]:
    """GET /recipes/informationBulk."""
    infos = []
    for r in book:
        if r["id"] not in ids:
            continue
        text_only = r.get("text_only", False)  # instructions as one text, no analysed steps
        infos.append(
            {
                "id": r["id"],
                "title": r["title"],
                "servings": r["servings"],
                "readyInMinutes": r["minutes"],
                "image": f"https://img.spoonacular.com/recipes/{r['id']}-556x370.jpg",
                "sourceUrl": f"https://example.com/recipes/{r['id']}",
                "extendedIngredients": [
                    {
                        "id": ingredient[0],
                        "name": ingredient[1],
                        "nameClean": ingredient[1],
                        "aisle": ingredient[2],
                        "amount": amount,
                        "unit": unit,
                        "measures": {"metric": {"amount": amount, "unitShort": unit}},
                    }
                    for ingredient, amount, unit in r["ingredients"]
                ],
                "spoonacularScore": 40 + r["id"] % 7,
                "instructions": "<ol>"
                + "".join(f"<li>{step[0]}</li>" for step in r["steps"])
                + "</ol>",
                "analyzedInstructions": []
                if text_only
                else [
                    {
                        "steps": [
                            {
                                "number": n,
                                "step": step[0],
                                "equipment": [{"name": e} for e in step[1]],
                                "ingredients": [
                                    {"id": 90000 + k, "name": name}
                                    for k, name in enumerate(step[2] if len(step) > 2 else [])
                                ],
                            }
                            for n, step in enumerate(r["steps"], start=1)
                        ]
                    }
                ],
            }
        )
    return infos


def search_for(groceries: list[str], book=BOOK):
    """What spoonacular.find_candidates() returns, without the network."""
    from app.services import spoonacular

    found = [spoonacular.parse_search_item(i) for i in find_by_ingredients(groceries, book=book)]
    kept, blockers = spoonacular.split_search(found)
    details = {i["id"]: i for i in information_bulk([c.id for c in kept], book=book)}
    candidates = [spoonacular.add_details(c, details[c.id]) for c in kept if c.id in details]
    return spoonacular.Search(candidates, blockers)


def candidates_for(groceries: list[str], book=BOOK):
    return search_for(groceries, book=book).candidates
