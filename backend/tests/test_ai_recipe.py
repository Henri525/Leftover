"""The local-AI recipe path, without a running Ollama (the model call is faked)."""

import asyncio

import pytest
from pydantic import ValidationError

from app.models import AIRequest
from app.services import ai_recipe


def request(*groceries, flagged=(), **kwargs):
    return AIRequest(groceries=[{"name": g, "flagged": g in flagged} for g in groceries], **kwargs)


def describe(brief, **kwargs):
    return AIRequest(mode="describe", brief=brief, **kwargs)


def answer(title, *ingredients, minutes=20, calories=450, carbs=40, servings=2, steps=None):
    return {
        "title": title,
        "description": f"A quick {title.lower()}.",
        "servings": servings,
        "difficulty": "Easy",
        "cuisine": "Asian",
        "ready_in_minutes": minutes,
        "nutrition": {"calories": calories, "protein": 20, "fat": 15, "carbs": carbs},
        "ingredients": [
            {"component": "Main", "name": n, "amount": a, "unit": u} for n, a, u in ingredients
        ],
        "steps": steps or [{"title": "Cook", "text": "Cook it in a pan for 10 minutes.", "minutes": 10}],
        "tips": ["Use cold rice so it does not get mushy."],
        "chef_note": "Swap spinach for kale if you like.",
        "prep_minutes": 5,
        "cook_minutes": minutes - 5,
        "storage": "Keeps 3 days in the fridge.",
        "appliances": ["pan"],
        "diet_tags": ["vegetarian"],
    }


FRIED_RICE = answer(
    "Spinach Egg Fried Rice",
    ("eggs", 2, "piece"),
    ("cooked rice", 300, "g"),
    ("spinach", 100, "g"),
    ("vegetable oil", 1, "tbsp"),
    ("salt", 0.5, "tsp"),
)
WITH_SOY = answer("Soy Fried Rice", ("egg", 2, "piece"), ("rice", 300, "g"), ("soy sauce", 2, "tbsp"))


def run(req, *answers):
    """generate() with _chat returning the given answers one after another."""
    queue = list(answers)
    calls = []

    async def fake_chat(messages, schema=None):
        calls.append(messages)
        return queue.pop(0)

    original = ai_recipe._chat
    ai_recipe._chat = fake_chat
    try:
        return asyncio.run(ai_recipe.generate(req)), calls
    finally:
        ai_recipe._chat = original


# --- request -------------------------------------------------------------------------


def test_request_needs_ingredients_or_a_description():
    with pytest.raises(ValidationError):
        AIRequest(mode="ingredients", groceries=[])
    with pytest.raises(ValidationError):
        AIRequest(mode="describe", brief="food")
    assert describe("Finger food for a birthday party").brief


# --- prompt --------------------------------------------------------------------------


def test_ingredient_prompt_names_groceries_pantry_and_flagged():
    prompt = ai_recipe.build_prompt(request("eggs", "rice", "spinach", flagged=("spinach",)))
    assert "eggs, rice, spinach" in prompt
    assert "Must use: spinach" in prompt
    assert "at least 2" in prompt


def test_describe_prompt_contains_the_wish_and_no_pantry_rule():
    prompt = ai_recipe.build_prompt(describe("Finger food for a birthday party with 10 guests"))
    assert "birthday party with 10 guests" in prompt
    assert "Use only the user's ingredients" not in prompt


def test_options_end_up_in_the_prompt():
    prompt = ai_recipe.build_prompt(
        request("eggs", style="gourmet", diets=["vegan"], quick=True, max_calories=500,
                exclude=["Spinach Egg Fried Rice"])
    )  # fmt: skip
    assert "Gourmet" in prompt
    assert "vegan: no meat" in prompt
    assert "at most 30 minutes" in prompt
    assert "500 kcal" in prompt
    assert "Spinach Egg Fried Rice" in prompt


def test_pantry_follows_the_diet():
    assert "butter" not in ai_recipe.pantry_text(request("eggs", diets=["dairy-free"]))
    assert "flour" not in ai_recipe.pantry_text(request("eggs", diets=["gluten-free"]))
    assert "butter" in ai_recipe.pantry_text(request("eggs"))


# --- checks --------------------------------------------------------------------------


def test_check_finds_extras_and_uses():
    result = ai_recipe.check(WITH_SOY, request("eggs", "rice", "spinach"))
    assert result.uses == ["eggs", "rice"]
    assert result.extras == ["soy sauce"]
    assert not result.ok


def test_describe_mode_allows_any_ingredient():
    assert ai_recipe.check(WITH_SOY, describe("Quick fried rice for two")).ok


@pytest.mark.parametrize(
    "diet, name, breaks",
    [
        ("vegetarian", "chicken breast", True),
        ("vegetarian", "eggs", False),
        ("vegan", "eggs", True),
        ("vegan", "butter", True),
        ("vegan", "peanut butter", False),
        ("vegan", "almond milk", False),
        ("vegan", "eggplant", False),
        ("dairy-free", "parmesan", True),
        ("dairy-free", "coconut milk", False),
        ("gluten-free", "flour", True),
        ("gluten-free", "rice flour", False),
        ("gluten-free", "soy sauce", True),
        ("gluten-free", "spaghetti", True),
    ],
)  # fmt: skip
def test_diet_words(diet, name, breaks):
    recipe = answer("Test", (name, 1, "piece"))
    result = ai_recipe.check(recipe, describe("Something tasty please", diets=[diet]))
    assert result.ok is not breaks


def test_keto_and_calorie_and_time_limits():
    req = describe("Dinner for two people", diets=["keto"], max_calories=500, quick=True)
    too_much = answer("Pasta", ("pasta", 200, "g"), carbs=60, calories=800, minutes=45)
    problems = " ".join(ai_recipe.check(too_much, req).problems)
    assert "keto" in problems and "800 kcal" in problems and "45 minutes" in problems
    fine = answer("Omelette", ("eggs", 3, "piece"), carbs=5, calories=400, minutes=15)
    assert ai_recipe.check(fine, req).ok


def test_same_dish_as_before_is_refused():
    req = request("eggs", "rice", "spinach", exclude=["Spinach Egg Fried Rice"])
    assert not ai_recipe.check(FRIED_RICE, req).ok


def test_flagged_grocery_must_be_used():
    req = request("eggs", "rice", "spinach", flagged=("spinach",))
    no_spinach = answer("Egg Rice", ("eggs", 2, "piece"), ("rice", 300, "g"))
    assert "spinach" in " ".join(ai_recipe.check(no_spinach, req).problems)


# --- whole flow ----------------------------------------------------------------------


def test_good_answer_becomes_a_rich_recipe():
    response, calls = run(request("eggs", "rice", "spinach", servings=2), FRIED_RICE)
    assert len(calls) == 1
    recipe = response.recipes[0]
    assert recipe.ai is True
    assert recipe.uses == ["eggs", "rice", "spinach"]
    assert [i.pantry for i in recipe.ingredients] == [False, False, False, True, True]
    assert recipe.description and recipe.difficulty == "Easy"
    assert recipe.nutrition.calories == 450
    assert recipe.step_details[0].title == "Cook" and recipe.step_details[0].minutes == 10
    assert recipe.steps == ["Cook it in a pan for 10 minutes."]
    assert recipe.tips and recipe.storage
    assert recipe.image_url is None


def test_describe_mode_takes_servings_from_the_answer():
    party = answer("Mini Quiches", ("eggs", 6, "piece"), ("flour", 200, "g"), servings=10)
    response, _ = run(describe("Finger food for a party with 10 guests"), party)
    recipe = response.recipes[0]
    assert recipe.servings == 10
    assert recipe.uses == []
    assert not any(i.pantry for i in recipe.ingredients)


def test_broken_rule_gets_one_retry_with_feedback():
    response, calls = run(request("eggs", "rice", "spinach"), WITH_SOY, FRIED_RICE)
    assert len(calls) == 2
    assert "soy sauce" in calls[1][-1]["content"]
    assert response.recipes[0].title == "Spinach Egg Fried Rice"


def test_gives_up_after_the_retry():
    response, calls = run(request("eggs", "rice", "spinach"), WITH_SOY, WITH_SOY)
    assert len(calls) == ai_recipe.TRIES
    assert response.recipes == []
    assert response.message == ai_recipe.NO_AI_RECIPE
    assert response.also_need == ["soy sauce"]


def test_settings_that_cannot_be_met_get_their_own_message():
    meat = answer("Chicken Wrap", ("chicken", 200, "g"))
    response, _ = run(describe("A quick lunch for one", diets=["vegetarian"]), meat, meat)
    assert response.message == ai_recipe.NO_FITTING_RECIPE


def test_ollama_not_running_is_reported():
    async def down(messages):
        raise ai_recipe.AIError("unavailable")

    original = ai_recipe._chat
    ai_recipe._chat = down
    try:
        response = asyncio.run(ai_recipe.generate(request("eggs")))
    finally:
        ai_recipe._chat = original
    assert response.failed is True
    assert "Ollama" in response.message


def test_amounts_are_removed_from_names():
    assert ai_recipe.clean_name("2 eggs") == "eggs"
    assert ai_recipe.clean_name("2 tbsp spinach") == "spinach"
    assert ai_recipe.clean_name("150 g of chicken breast") == "chicken breast"
    assert ai_recipe.clean_name("1/2 cup rice") == "rice"
    assert ai_recipe.clean_name("chicken breast") == "chicken breast"


def test_messy_answer_is_cleaned_up():
    messy = dict(
        FRIED_RICE,
        appliances=["pan", "air fryer", "pan"],
        steps=["Just a plain string step."],
        nutrition={"calories": "lots"},
        difficulty="Super hard",
    )
    req = request("eggs", "rice", "spinach")
    recipe = ai_recipe.to_recipe(messy, req, ai_recipe.check(messy, req))
    assert [a.value for a in recipe.appliances] == ["pan"]
    assert recipe.steps == ["Just a plain string step."]
    assert recipe.nutrition is None
    assert recipe.difficulty is None


def test_chef_system_prompt_is_loaded_with_the_app_rules():
    assert ai_recipe.SYSTEM.startswith("You are an experienced chef")
    assert "Answer only with JSON" in ai_recipe.SYSTEM
    assert "beats" in ai_recipe.SYSTEM  # the fridge rule comes first


def test_times_components_and_chef_note_reach_the_recipe():
    response, _ = run(request("eggs", "rice", "spinach"), FRIED_RICE)
    recipe = response.recipes[0]
    assert (recipe.prep_minutes, recipe.cook_minutes, recipe.ready_in_minutes) == (5, 15, 20)
    assert recipe.ingredients[0].component == "Main"
    assert recipe.chef_note.startswith("Swap spinach")


def test_each_parallel_slot_gets_its_own_direction():
    prompts = [ai_recipe.build_prompt(request("eggs", "rice", slot=i)) for i in range(3)]
    for i, prompt in enumerate(prompts):
        assert f"idea {i + 1} of 3" in prompt
        assert ai_recipe.ANGLES[i] in prompt
    assert "of 3 for the same request" not in ai_recipe.build_prompt(request("eggs", "rice"))


def test_chat_uses_a_big_context_and_keeps_the_model_loaded():
    body = ai_recipe.chat_body([{"role": "user", "content": "hi"}])
    assert body["options"]["num_ctx"] >= 8192
    assert body["keep_alive"]
    assert body["format"] is ai_recipe.SCHEMA


# --- three different dishes ------------------------------------------------------------


@pytest.mark.parametrize(
    "a, b, similar",
    [
        ("Vegan and Vegetarian Cozy Winter Stew", "Cozy Vegan and Vegetarian Winter Stew", True),
        ("Vegan and Vegetarian Cozy Winter Stew", "Vegan and Vegetarian Cozy Winter Soup", False),
        ("Lentil Stew", "Hearty Lentil Stew with Carrots", True),
        ("Mini Spinach Quiches", "Tomato Bruschetta", False),
    ],
)  # fmt: skip
def test_too_similar(a, b, similar):
    assert ai_recipe.too_similar(a, b) is similar


def test_grocery_words_do_not_make_titles_similar():
    req = request("eggs", "rice", "spinach")
    ignore = ai_recipe.grocery_words(req)
    assert not ai_recipe.too_similar("Spinach Egg Fried Rice", "Spinach Rice Soup", ignore)
    assert ai_recipe.too_similar("Spinach Rice Soup", "Creamy Rice and Spinach Soup", ignore)


def ideas(*pairs):
    return {"ideas": [{"title": t, "kind": k} for t, k in pairs]}


def test_pick_ideas_keeps_three_different_dishes():
    req = request("eggs", "rice", "spinach")
    answer = ideas(("Spinach Egg Fried Rice", "pan dish"), ("Spinach Rice Soup", "soup"),
                   ("Baked Spinach Rice Cakes", "bake"))  # fmt: skip
    assert ai_recipe.pick_ideas(answer, req) == [
        "Spinach Egg Fried Rice", "Spinach Rice Soup", "Baked Spinach Rice Cakes"
    ]  # fmt: skip


def test_pick_ideas_refuses_the_same_dish_twice():
    req = describe("Something cozy for a winter evening")
    answer = ideas(("Vegan Cozy Winter Stew", "stew"), ("Cozy Vegan Winter Stew", "stew"),
                   ("Winter Soup", "soup"))  # fmt: skip
    assert ai_recipe.pick_ideas(answer, req) == []


def test_pick_ideas_refuses_three_of_the_same_kind_in_ingredient_mode():
    req = request("eggs", "rice", "spinach")
    answer = ideas(("Egg Rice Stew", "stew"), ("Spinach Stew", "stew"), ("Rice Stew", "stew"))
    assert ai_recipe.pick_ideas(answer, req) == []


def test_pick_ideas_skips_earlier_dishes():
    req = request("eggs", "rice", "spinach", exclude=["Spinach Egg Fried Rice"])
    answer = ideas(("Egg Fried Rice with Spinach", "pan dish"), ("Spinach Rice Soup", "soup"),
                   ("Baked Rice Cakes", "bake"))  # fmt: skip
    assert ai_recipe.pick_ideas(answer, req) == []


def test_plan_ideas_retries_once_then_gives_up():
    same = ideas(("Stew", "stew"), ("Stew", "stew"), ("Stew", "stew"))
    good = ideas(("Fried Rice", "pan dish"), ("Rice Soup", "soup"), ("Rice Bake", "bake"))
    queue, calls = [same, good], []

    async def fake_chat(messages, schema=None):
        calls.append(schema)
        return queue.pop(0)

    original = ai_recipe._chat
    ai_recipe._chat = fake_chat
    try:
        result = asyncio.run(ai_recipe.plan_ideas(request("eggs", "rice")))
    finally:
        ai_recipe._chat = original
    assert result == ["Fried Rice", "Rice Soup", "Rice Bake"]
    assert calls == [ai_recipe.IDEAS_SCHEMA, ai_recipe.IDEAS_SCHEMA]


def test_recipe_prompt_names_the_planned_dish():
    prompt = ai_recipe.build_prompt(request("eggs", "rice", dish="Baked Spinach Rice Cakes"))
    assert '"Baked Spinach Rice Cakes"' in prompt
    assert "Write exactly this dish" in prompt
    assert "without diet words" in prompt
