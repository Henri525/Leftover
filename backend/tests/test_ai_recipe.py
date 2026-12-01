"""The local-AI recipe path, without a running Ollama (the model call is faked)."""

import asyncio

import pytest
from pydantic import ValidationError

from app.models import AIRequest, Appliance
from app.services import ai_recipe

# What the user has, unless a test says otherwise: enough for every test recipe.
HAVE = {"eggs": (6, "piece"), "egg": (6, "piece"), "rice": (500, "g"), "spinach": (200, "g")}


def grocery(name, flagged=False, quantity=None, unit=None):
    default = HAVE.get(name, (1000, "g"))
    return {
        "name": name,
        "quantity": quantity or default[0],
        "unit": unit or default[1],
        "flagged": flagged,
    }


def request(*groceries, flagged=(), **kwargs):
    return AIRequest(groceries=[grocery(g, g in flagged) for g in groceries], **kwargs)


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
        "steps": steps
        or [{"title": "Cook", "text": "Cook it in a pan for 10 minutes.", "minutes": 10}],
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
WITH_SOY = answer(
    "Soy Fried Rice", ("egg", 2, "piece"), ("rice", 300, "g"), ("soy sauce", 2, "tbsp")
)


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


def test_request_needs_groceries_with_quantity_and_unit():  # FR-8, FR-30, FR-32, FR-42
    with pytest.raises(ValidationError):
        AIRequest(groceries=[])
    with pytest.raises(ValidationError):
        AIRequest(groceries=[{"name": "eggs"}])
    with pytest.raises(ValidationError):
        AIRequest(groceries=[{"name": "eggs", "quantity": 0, "unit": "piece"}])
    with pytest.raises(ValidationError):
        AIRequest(groceries=[{"name": "eggs", "quantity": 2, "unit": "dozen"}])
    assert request("eggs").groceries[0].quantity == 6


def test_servings_from_1_to_6_default_1():  # FR-43, FR-44
    assert request("eggs").servings == 1
    assert request("eggs", servings=6).servings == 6
    with pytest.raises(ValidationError):
        request("eggs", servings=7)


# --- prompt --------------------------------------------------------------------------


def test_prompt_names_groceries_amounts_basics_appliances_and_flagged():
    req = request("eggs", "rice", "spinach", flagged=("spinach",), basics=["salt", "oil"],
                  appliances=["stove", "pan"])  # fmt: skip
    prompt = ai_recipe.build_prompt(req)
    assert "eggs (up to 6 piece), rice (up to 500 g), spinach (up to 200 g)" in prompt
    assert "upper limits, not amounts to use up" in prompt
    assert "at least one of these, they go off soon: spinach" in prompt
    assert "basics the user has: oil and salt." in prompt
    assert "Appliances the user has: stove, pan." in prompt
    assert "There is no oven" in prompt
    assert "at least 2" in prompt


def test_wish_ends_up_in_the_prompt_but_does_not_loosen_the_rules():
    prompt = ai_recipe.build_prompt(request("eggs", "rice", brief="for a birthday party"))
    assert "for a birthday party" in prompt
    assert "Use only the user's ingredients" in prompt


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


def test_pantry_follows_the_selection_and_the_diet():
    assert "butter" not in ai_recipe.pantry_text(request("eggs", diets=["dairy-free"]))
    assert "flour" not in ai_recipe.pantry_text(request("eggs", diets=["gluten-free"]))
    assert "butter" in ai_recipe.pantry_text(request("eggs"))
    assert ai_recipe.pantry_text(request("eggs", basics=["salt"])) == "salt"
    assert ai_recipe.pantry_text(request("eggs", basics=[])) == "none"


# --- checks --------------------------------------------------------------------------


def test_check_finds_extras_and_uses():  # FR-11
    result = ai_recipe.check(WITH_SOY, request("eggs", "rice", "spinach"))
    assert result.uses == ["eggs", "rice"]
    assert result.extras == ["soy sauce"]
    assert not result.ok


def test_only_selected_basics_are_free():  # FR-2, FR-11
    no_oil = request("eggs", "rice", "spinach", basics=["salt"])
    assert ai_recipe.check(FRIED_RICE, no_oil).extras == ["vegetable oil"]
    spices = answer("Spiced Rice", ("rice", 200, "g"), ("eggs", 2, "piece"), ("paprika", 1, "tsp"))
    assert ai_recipe.check(spices, request("eggs", "rice", basics=["spices"])).ok
    assert not ai_recipe.check(spices, request("eggs", "rice", basics=["salt"])).ok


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
    recipe = answer("Test", (name, 100, "g"))
    result = ai_recipe.check(
        recipe, AIRequest(groceries=[grocery(name, quantity=1000, unit="g")], diets=[diet])
    )
    assert result.ok is not breaks


def test_keto_and_calorie_and_time_limits():
    req = request("pasta", "eggs", diets=["keto"], max_calories=500, quick=True)
    too_much = answer("Pasta", ("pasta", 200, "g"), ("eggs", 1, "piece"), carbs=60, calories=800,
                      minutes=45)  # fmt: skip
    problems = " ".join(ai_recipe.check(too_much, req).problems)
    assert "keto" in problems and "800 kcal" in problems and "45 minutes" in problems
    fine = answer("Omelette", ("eggs", 3, "piece"), ("pasta", 50, "g"), carbs=5, calories=400,
                  minutes=15)  # fmt: skip
    assert ai_recipe.check(fine, req).ok


def test_same_dish_as_before_is_refused():
    req = request("eggs", "rice", "spinach", exclude=["Spinach Egg Fried Rice"])
    assert not ai_recipe.check(FRIED_RICE, req).ok


def test_at_least_one_flagged_grocery_is_used():  # FR-13
    req = request("eggs", "rice", "spinach", flagged=("spinach", "eggs"))
    no_flagged = answer("Plain Rice", ("rice", 300, "g"), ("salt", 1, "tsp"))
    req_one = request("rice", "eggs", "spinach", flagged=("spinach", "eggs"))
    assert "use at least one" in " ".join(ai_recipe.check(no_flagged, req_one).problems)
    egg_rice = answer("Egg Rice", ("eggs", 2, "piece"), ("rice", 200, "g"))
    assert ai_recipe.check(egg_rice, req).ok  # eggs is flagged, spinach is not needed too


def test_more_than_the_user_has_is_refused():  # FR-20
    req = AIRequest(groceries=[grocery("eggs", quantity=2), grocery("rice")])
    four_eggs = answer("Egg Rice", ("eggs", 4, "piece"), ("rice", 300, "g"))
    problems = " ".join(ai_recipe.check(four_eggs, req).problems)
    assert "uses 4 piece eggs, but the user has only 2 piece" in problems


def test_amounts_of_one_grocery_are_added_up():
    req = AIRequest(groceries=[grocery("eggs", quantity=3), grocery("rice")])
    split = answer("Egg Rice", ("eggs", 2, "piece"), ("egg", 2, "piece"), ("rice", 100, "g"))
    assert not ai_recipe.check(split, req).ok


def test_amounts_are_converted_between_g_and_kg_and_ml_and_l():  # FR-45
    req = AIRequest(groceries=[grocery("rice", quantity=0.5, unit="kg"),
                               grocery("milk", quantity=1, unit="l")], servings=4)  # fmt: skip
    fits = answer("Rice Pudding", ("rice", 400, "g"), ("milk", 800, "ml"))
    assert ai_recipe.check(fits, req).ok
    too_much = answer("Rice Pudding", ("rice", 600, "g"), ("milk", 2, "l"))
    problems = " ".join(ai_recipe.check(too_much, req).problems)
    assert "uses 0.6 kg rice" in problems and "uses 2 l milk" in problems


def test_a_different_kind_of_unit_must_be_rewritten():
    req = AIRequest(groceries=[grocery("eggs", quantity=4), grocery("rice")])
    in_grams = answer("Egg Rice", ("eggs", 120, "g"), ("rice", 100, "g"))
    assert "Give eggs in piece" in " ".join(ai_recipe.check(in_grams, req).problems)


def test_amounts_of_basics_are_not_checked():  # FR-29
    lots_of_oil = answer("Egg Rice", ("eggs", 2, "piece"), ("rice", 100, "g"), ("oil", 500, "ml"))
    assert ai_recipe.check(lots_of_oil, request("eggs", "rice")).ok


def test_appliances_are_read_from_the_steps():  # FR-17, D-7
    steps = [{"title": "Fry", "text": "Fry the eggs in a pan over medium heat.", "minutes": 5},
             {"title": "Bake", "text": "Bake in the oven at 200 °C for 20 minutes.", "minutes": 20}]  # fmt: skip
    recipe = dict(answer("Egg Bake", ("eggs", 2, "piece")), appliances=["stove"], steps=steps)
    assert ai_recipe.needed_appliances(recipe) == [Appliance.stove, Appliance.oven, Appliance.pan]


def test_appliance_the_user_has_not_selected_is_refused():  # FR-12
    req = request("eggs", "rice", appliances=["stove", "pan"])
    steps = [{"title": "Bake", "text": "Bake the rice cakes in the oven.", "minutes": 20}]
    baked = dict(answer("Rice Cakes", ("eggs", 2, "piece"), ("rice", 200, "g")), steps=steps)
    assert "needs oven" in " ".join(ai_recipe.check(baked, req).problems)
    assert ai_recipe.check(answer("Egg Rice", ("eggs", 2, "piece"), ("rice", 200, "g")), req).ok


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


def test_recipe_is_written_for_the_chosen_servings():
    response, calls = run(request("eggs", "rice", "spinach", servings=3), FRIED_RICE)
    assert response.recipes[0].servings == 3
    assert "Servings: 3." in calls[0][-1]["content"]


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


def test_too_little_of_a_grocery_gets_its_own_message():
    req = AIRequest(groceries=[grocery("eggs", quantity=1), grocery("rice")])
    greedy = answer("Egg Rice", ("eggs", 3, "piece"), ("rice", 100, "g"))
    response, _ = run(req, greedy, greedy)
    assert response.message.startswith("The AI needed more of eggs than you have")


def test_settings_that_cannot_be_met_get_their_own_message():
    meat = answer("Chicken Wrap", ("chicken", 200, "g"))
    response, _ = run(request("chicken", diets=["vegetarian"]), meat, meat)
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
    assert [a.value for a in recipe.appliances] == ["stove", "pan"]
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


def ideas(*pairs, needs=("eggs", "rice")):
    return {"ideas": [{"title": t, "kind": k, "ingredients": list(needs)} for t, k in pairs]}


def test_pick_ideas_keeps_three_different_dishes():
    req = request("eggs", "rice", "spinach")
    answer = ideas(("Spinach Egg Fried Rice", "pan dish"), ("Spinach Rice Soup", "soup"),
                   ("Baked Spinach Rice Cakes", "bake"))  # fmt: skip
    assert ai_recipe.pick_ideas(answer, req).ideas == [
        "Spinach Egg Fried Rice", "Spinach Rice Soup", "Baked Spinach Rice Cakes"
    ]  # fmt: skip


def test_pick_ideas_refuses_the_same_dish_twice():
    req = request("eggs", "rice", "spinach")
    answer = ideas(("Vegan Cozy Winter Stew", "stew"), ("Cozy Vegan Winter Stew", "stew"),
                   ("Winter Soup", "soup"))  # fmt: skip
    assert ai_recipe.pick_ideas(answer, req).ideas == ["Vegan Cozy Winter Stew", "Winter Soup"]


def test_pick_ideas_refuses_three_of_the_same_kind():
    req = request("eggs", "rice", "spinach")
    answer = ideas(("Egg Rice Stew", "stew"), ("Spinach Curry", "stew"), ("Rice Congee", "stew"))
    plan = ai_recipe.pick_ideas(answer, req)
    assert len(plan.ideas) == 1 and "same kind" in plan.problems[0]


def test_pick_ideas_skips_earlier_dishes():
    req = request("eggs", "rice", "spinach", exclude=["Spinach Egg Fried Rice"])
    answer = ideas(("Egg Fried Rice with Spinach", "pan dish"), ("Spinach Rice Soup", "soup"),
                   ("Baked Rice Cakes", "bake"))  # fmt: skip
    assert ai_recipe.pick_ideas(answer, req).ideas == ["Spinach Rice Soup", "Baked Rice Cakes"]


def test_pick_ideas_refuses_dishes_that_need_more_than_the_fridge():  # D-6
    req = request("eggs", "chicken", "tomatoes", "cheese")
    answer = {"ideas": [
        {"title": "Chicken Fajitas", "kind": "pan dish",
         "ingredients": ["chicken", "tortillas", "sour cream", "tomatoes"]},
        {"title": "Tomato Basil Omelette", "kind": "pan dish",
         "ingredients": ["eggs", "tomatoes", "fresh basil"]},
        {"title": "Cheesy Chicken Skillet", "kind": "pan dish",
         "ingredients": ["chicken", "cheese", "tomatoes", "salt", "paprika"]},
    ]}  # fmt: skip
    plan = ai_recipe.pick_ideas(answer, req)
    assert plan.ideas == ["Cheesy Chicken Skillet"]
    assert plan.extras == ["tortillas", "sour cream", "fresh basil"]


def test_pick_ideas_refuses_oven_dishes_without_an_oven():
    req = request("eggs", "rice", appliances=["stove", "pan", "pot"])
    answer = ideas(("Egg Fried Rice", "pan dish"), ("Rice Soup", "soup"),
                   ("Baked Rice Cakes", "bake"))  # fmt: skip
    plan = ai_recipe.pick_ideas(answer, req)
    assert plan.ideas == ["Egg Fried Rice", "Rice Soup"]
    assert "needs an oven" in plan.problems[0]


def run_plan(req, *answers):
    queue, calls = list(answers), []

    async def fake_chat(messages, schema=None):
        calls.append(messages)
        return queue.pop(0)

    original = ai_recipe._chat
    ai_recipe._chat = fake_chat
    try:
        return asyncio.run(ai_recipe.plan_ideas(req)), calls
    finally:
        ai_recipe._chat = original


def test_plan_ideas_retries_once_with_the_reasons():
    same = ideas(("Stew", "stew"), ("Stew", "stew"), ("Stew", "stew"))
    good = ideas(("Fried Rice", "pan dish"), ("Rice Soup", "soup"), ("Rice Bake", "bake"))
    plan, calls = run_plan(request("eggs", "rice"), same, good)
    assert plan.ideas == ["Fried Rice", "Rice Soup", "Rice Bake"]
    assert len(calls) == 2
    assert "same dish" in calls[1][-1]["content"]


def test_plan_ideas_keeps_the_better_try_and_what_was_missing():
    fajitas = {"ideas": [{"title": "Fajitas", "kind": "pan dish", "ingredients": ["tortillas"]}]}
    plan, calls = run_plan(request("eggs", "rice"), fajitas, fajitas)
    assert plan.ideas == [] and plan.extras == ["tortillas"]
    assert len(calls) == ai_recipe.TRIES


def test_recipe_prompt_names_the_planned_dish():
    prompt = ai_recipe.build_prompt(request("eggs", "rice", dish="Baked Spinach Rice Cakes"))
    assert '"Baked Spinach Rice Cakes"' in prompt
    assert "Write exactly this dish" in prompt
    assert "without diet words" in prompt


def test_wrong_kind_of_unit_names_the_grocery_not_the_settings():  # D-9, FR-36
    req = AIRequest(groceries=[grocery("tomatoes", quantity=4, unit="piece"), grocery("rice")])
    in_grams = answer("Tomato Rice", ("tomatoes", 400, "g"), ("rice", 200, "g"))
    response, _ = run(req, in_grams, in_grams)
    assert response.recipes == []
    assert "tomatoes in another unit than the one you entered (piece)" in response.message
    assert "settings" not in response.message


@pytest.mark.parametrize("herb", ["dried herbs and spices", "oregano", "dried chili peppers"])
def test_spices_count_as_the_selected_basic(herb):  # D-8, FR-2, FR-29
    with_herb = answer("Egg Rice", ("eggs", 2, "piece"), ("rice", 200, "g"), (herb, 1, "g"))
    assert ai_recipe.check(with_herb, request("eggs", "rice", basics=["spices"])).ok
    assert not ai_recipe.check(with_herb, request("eggs", "rice", basics=["salt"])).ok


def test_stock_is_not_the_users_chicken():  # DECIDE-11, NFR-1, NFR-2
    req = request("chicken", "rice", flagged=("chicken",))
    stock = answer("Rice", ("chicken stock", 300, "ml"), ("rice", 200, "g"))
    result = ai_recipe.check(stock, req)
    assert result.extras == ["chicken stock"]
    assert "none of chicken" in " ".join(result.problems)


def test_pick_ideas_refuses_dishes_that_need_a_missing_pot_or_stove():  # D-11
    req = request("eggs", "rice", appliances=["oven", "microwave"])
    answer = ideas(("Egg Fried Rice", "pan dish"), ("Rice Soup", "soup"),
                   ("Baked Rice Cakes", "bake"))  # fmt: skip
    plan = ai_recipe.pick_ideas(answer, req)
    assert plan.ideas == ["Baked Rice Cakes"]
    assert "needs a stove and a pan" in plan.problems[0]
    assert "needs a stove and a pot" in plan.problems[1]


def test_prompt_names_every_missing_appliance():  # D-11
    prompt = ai_recipe.build_ideas_prompt(request("eggs", appliances=["stove", "pot"]))
    assert "There is no pan" in prompt and "There is no oven" in prompt
    assert "one pan or skillet dish" not in prompt and "one soup or stew" in prompt


def test_without_options_the_message_does_not_blame_settings():  # D-12
    empty = answer("Nothing", ("eggs", 2, "piece"))
    empty["steps"] = []
    response, _ = run(request("eggs", "rice"), empty, empty)
    assert response.message == ai_recipe.NO_PASSING_RECIPE


def test_far_more_than_a_portion_per_serving_is_refused():  # whole bag of rice for one
    req = request("eggs", "rice", "spinach")  # 1 serving, 500 g rice in the fridge
    all_the_rice = answer("Spinach Rice", ("rice", 400, "g"), ("eggs", 3, "piece"))
    problems = " ".join(ai_recipe.check(all_the_rice, req).problems)
    assert "400 g rice per serving" in problems
    assert "does not have to use up everything" in problems
    normal = answer("Spinach Rice", ("rice", 80, "g"), ("eggs", 2, "piece"))
    assert ai_recipe.check(normal, req).ok


def test_portions_scale_with_the_servings():
    four = request("eggs", "rice", servings=4)
    assert ai_recipe.check(answer("Rice", ("rice", 400, "g"), ("eggs", 4, "piece")), four).ok
    assert ai_recipe.portion_limit("chicken stock") is None
    assert ai_recipe.portion_limit("cooked rice") == ("amount", 500.0)


def test_too_much_per_serving_gets_its_own_message():
    greedy = answer("Rice", ("rice", 450, "g"), ("eggs", 2, "piece"))
    response, _ = run(request("eggs", "rice"), greedy, greedy)
    assert response.message.startswith("The AI kept using far too much rice per serving")
