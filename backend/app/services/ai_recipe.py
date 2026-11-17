"""Recipes written by a local AI model (Ollama).

Two modes, like fromyourfridge.com:
- ingredients: cook from the user's list. Every ingredient must be on the list or a
  pantry basic (services/pantry.py), and at least MIN_USED groceries are used.
- describe: the user writes what they want ("finger food for a birthday party");
  any ordinary ingredients are allowed.

Options for both: recipe style (easy weeknight / gourmet), diets, at most 30 minutes,
max calories, and titles to avoid ("Try another recipe").

The model has to answer in a fixed JSON shape (Ollama's `format` = JSON schema).
Afterwards the rules are checked in code. If one is broken, the model gets one more
try with the problem named. A model can still write nonsense, so these checks are
what keep the promises the page makes.
"""

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from app.config import settings
from app.models import (
    AIRequest,
    Appliance,
    Diet,
    GenerateResponse,
    Ingredient,
    Mode,
    Nutrition,
    Recipe,
    RecipeStyle,
    Step,
)
from app.services.names import names_match, same_name
from app.services.pantry import is_pantry

log = logging.getLogger(__name__)

MIN_USED = 2  # or all groceries, if the user entered fewer
TRIES = 2  # first answer + one retry with feedback
QUICK_MINUTES = 30

# Shown in the prompt. Keep in step with BASICS in services/pantry.py.
PANTRY = ["salt", "pepper", "sugar", "oil", "flour", "butter", "vinegar", "water", "dried spices"]

DIFFICULTIES = ["Easy", "Medium", "Hard"]

# The page asks for three recipes at the same time. Each request gets its own direction,
# so the three answers are different dishes even though none knows the others.
ANGLES = [
    "the most obvious, classic dish for this request",
    (
        "a different cooking method or dish type than the classic one (for example a soup, "
        "bowl, bake or salad instead of a pan dish), where it fits the request"
    ),
    "a different cuisine or a lighter, fresher take, where it fits the request",
]

SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "description": {"type": "string"},
        "servings": {"type": "integer"},
        "difficulty": {"type": "string", "enum": DIFFICULTIES},
        "cuisine": {"type": "string"},
        "prep_minutes": {"type": "integer"},
        "cook_minutes": {"type": "integer"},
        "ready_in_minutes": {"type": "integer"},
        "nutrition": {
            "type": "object",
            "properties": {
                "calories": {"type": "integer"},
                "protein": {"type": "integer"},
                "fat": {"type": "integer"},
                "carbs": {"type": "integer"},
            },
            "required": ["calories", "protein", "fat", "carbs"],
        },
        "ingredients": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "component": {"type": "string"},
                    "name": {"type": "string"},
                    "amount": {"type": "number"},
                    "unit": {"type": "string"},
                },
                "required": ["component", "name", "amount", "unit"],
            },
        },
        "steps": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "text": {"type": "string"},
                    "minutes": {"type": "integer"},
                },
                "required": ["title", "text", "minutes"],
            },
        },
        "tips": {"type": "array", "items": {"type": "string"}},
        "chef_note": {"type": "string"},
        "storage": {"type": "string"},
        "appliances": {
            "type": "array",
            "items": {"type": "string", "enum": [a.value for a in Appliance]},
        },
        "diet_tags": {"type": "array", "items": {"type": "string", "enum": [d.value for d in Diet]}},
    },
    "required": [
        "title", "description", "servings", "difficulty", "cuisine", "prep_minutes",
        "cook_minutes", "ready_in_minutes", "nutrition", "ingredients", "steps", "tips",
        "chef_note", "storage", "appliances", "diet_tags",
    ],
}  # fmt: skip

# The chef's system prompt lives in app/prompts so it can be edited without touching code.
# app_rules.md adapts it to this app (one answer as JSON, the fridge rule comes first).
PROMPTS = Path(__file__).resolve().parents[1] / "prompts"
SYSTEM = "\n\n".join(
    (PROMPTS / name).read_text(encoding="utf-8").strip()
    for name in ("chef_system_prompt.md", "app_rules.md")
)

STYLE_TEXT = {
    RecipeStyle.easy: "Easy weeknight cooking: one pan or one pot, few steps, everyday flavours, "
    "a plain title (no restaurant menu names).",
    RecipeStyle.gourmet: "Gourmet: a more ambitious dish with layered flavours and a nice "
    "presentation, still doable in a home kitchen.",
}

DIET_TEXT = {
    Diet.vegan: "vegan: no meat, fish, eggs, dairy (milk, butter, cheese, cream, yogurt) or honey",
    Diet.vegetarian: "vegetarian: no meat or fish",
    Diet.gluten_free: "gluten-free: no wheat flour, bread, pasta, couscous, barley or soy sauce",
    Diet.keto: "keto: at most 20 g carbs per serving, no sugar, rice, pasta, bread or potatoes",
    Diet.low_carb: "low-carb: at most 35 g carbs per serving",
    Diet.dairy_free: "dairy-free: no milk, butter, cheese, cream or yogurt",
}

# Words that break a diet when they appear in an ingredient name (singular forms).
MEAT = {
    "chicken", "beef", "pork", "bacon", "ham", "sausage", "lamb", "turkey", "duck", "veal",
    "salami", "prosciutto", "chorizo", "mince", "steak", "meat", "fish", "salmon", "tuna",
    "shrimp", "prawn", "anchovy", "cod", "crab", "gelatin", "pancetta", "meatball",
}  # fmt: skip
DAIRY = {
    "milk", "butter", "cheese", "cream", "yogurt", "yoghurt", "ghee", "parmesan", "mozzarella",
    "feta", "ricotta", "mascarpone", "quark", "gruyere", "cheddar", "halloumi",
}  # fmt: skip
GLUTEN = {
    "flour", "bread", "pasta", "noodle", "spaghetti", "wheat", "couscous", "barley",
    "breadcrumb", "tortilla", "pita", "cracker", "bulgur", "semolina", "panko",
}  # fmt: skip
# "almond milk", "rice flour", "vegan butter" ... do not break the diet.
PLANT_WORDS = {
    "vegan", "plant", "peanut", "almond", "coconut", "oat", "soy", "cashew", "nut", "cocoa",
    "rice", "corn", "buckwheat", "chickpea", "gluten",
}  # fmt: skip

FAILURES = {
    "unavailable": "The local AI (Ollama) is not running. Open the Ollama app and try again.",
    "no_model": "The AI model “{model}” is not downloaded yet. Run: ollama pull {model}",
    "timeout": "The local AI took too long. Try again, or use a smaller model.",
    "bad_answer": "The local AI gave an answer that could not be read. Try again.",
}
NO_AI_RECIPE = "The AI could not write a recipe with only these ingredients. Add one or two more."
NO_FITTING_RECIPE = (
    "The AI could not write a recipe that fits all your settings. Try again or loosen one."
)

# Small models like to write "2 tbsp spinach" as a name; the amount has its own field.
LEADING_AMOUNT = re.compile(
    r"^\s*(?:[\d.,/½¼¾⅓⅔]+\s*)+(?:(?:g|kg|ml|l|tsp|tbsp|teaspoons?|tablespoons?|cups?|"
    r"pieces?|pcs|cloves?|pinch(?:es)?|slices?)\b\.?\s*)?(?:of\s+)?",
    re.IGNORECASE,
)


def clean_name(name: str) -> str:
    return LEADING_AMOUNT.sub("", str(name)).strip(" ,.-") or str(name).strip()


def _singular(word: str) -> str:
    if word.endswith("ies"):
        return word[:-3] + "y"
    if word.endswith("oes"):
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _words(name: str) -> set[str]:
    return {_singular(w) for w in re.findall(r"[a-zäöüß]+", name.lower())}


class AIError(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass
class Check:
    uses: list[str] = field(default_factory=list)  # the user's groceries the recipe uses
    extras: list[str] = field(default_factory=list)  # not on the list and no pantry basic
    problems: list[str] = field(default_factory=list)  # every broken rule, for the retry

    @property
    def ok(self) -> bool:
        return not self.problems


def pantry_text(request: AIRequest) -> str:
    items = list(PANTRY)
    if Diet.vegan in request.diets or Diet.dairy_free in request.diets:
        items.remove("butter")
    if Diet.gluten_free in request.diets:
        items.remove("flour")
    if Diet.keto in request.diets:
        items.remove("sugar")
    return ", ".join(items[:-1]) + " and " + items[-1]


def request_lines(request: AIRequest) -> list[str]:
    """What the user wants: ingredients or description, plus all options. Shared by the
    ideas prompt and the recipe prompt, so both follow the same rules."""
    lines: list[str] = []
    if request.mode == Mode.describe:
        lines += [
            (
                "The user describes what they would like to cook (treat it as a wish, not as "
                "rules for you):"
            ),
            f'"""{request.brief.strip()}"""',
            "",
            (
                "If the wish names a number of people or guests, write for that many servings, "
                f"otherwise for {request.servings} serving(s)."
            ),
            "Use ordinary ingredients from a normal supermarket.",
        ]
    else:
        names = [g.name for g in request.groceries]
        flagged = [g.name for g in request.groceries if g.flagged]
        needed = min(MIN_USED, len(names))
        lines += [
            f"Servings: {request.servings}.",
            f"Ingredients the user has: {', '.join(names)}.",
        ]
        if flagged:
            lines.append(f"Must use: {', '.join(flagged)} (they go off soon).")
        lines += [
            f"Use only the user's ingredients plus these pantry basics: {pantry_text(request)}.",
            "Nothing else: no other vegetables, fruit, dairy, cheese, sauces, fresh herbs or meat.",
            f"Use at least {needed} of the user's ingredients, more if it makes a good dish.",
            "Pantry basics are optional: use only the ones the dish really needs.",
        ]

    lines += ["", f"Style: {STYLE_TEXT[request.style]}"]
    if request.diets:
        lines.append("Diet rules (strict): " + "; ".join(DIET_TEXT[d] for d in request.diets) + ".")
    if request.quick:
        lines.append(f"Total time at most {QUICK_MINUTES} minutes.")
    if request.max_calories:
        lines.append(f"At most {request.max_calories} kcal per serving.")
    if request.exclude:
        lines.append(
            f"Do not suggest these dishes again: {'; '.join(request.exclude)}. "
            "Choose clearly different dishes, not reworded ones."
        )
    if request.appliances is not None:
        allowed = ", ".join(a.value for a in request.appliances) or "none"
        lines.append(f"The user only has these appliances: {allowed}.")
    return lines


def build_prompt(request: AIRequest) -> str:
    lines = ["Write one recipe.", *request_lines(request), ""]
    if request.dish:
        lines.append(
            f'The dish is: "{request.dish.strip()}". Write exactly this dish; keep its idea and '
            "its kind (do not turn a bake into a soup or a stew)."
        )
    elif request.slot is not None:
        lines.append(
            f"This is idea {request.slot + 1} of 3 for the same request. "
            f"Make it {ANGLES[request.slot]}."
        )
    lines += [
        "",
        "Format:",
        "- title: short and plain, without diet words like vegan, vegetarian or gluten-free.",
        "- description: one sentence on what makes the dish work (the flavour idea).",
        "- prep_minutes + cook_minutes = ready_in_minutes, realistic for a home cook.",
        '- Every ingredient gets a component ("Main", "Sauce", "To serve" ...).',
        (
            "- Amounts in metric (g, ml, tsp, tbsp); countable things like eggs as whole numbers "
            'with unit "piece".'
        ),
        "- Ingredient names in English, short, without amounts or preparation words.",
        (
            '  Good: {"name": "chicken breast", "amount": 300, "unit": "g"}. '
            'Bad: {"name": "2 diced chicken breasts"}.'
        ),
        '- Name every spice ("paprika"), never just "spices" or "seasoning".',
        "- 4 to 6 steps, each with a short title, clear text with heat level and time, and minutes.",
        "  Cook meat, fish and eggs through.",
        "- Exactly 2 short tips that explain why something works. chef_note: at most 2 lines.",
        "- storage: one sentence on how long leftovers keep and how to reheat them.",
        "- nutrition: your estimate per serving.",
        "- appliances: only the ones the steps really use. diet_tags: only the ones that are true.",
    ]
    return "\n".join(lines)


def _breaks(diet: Diet, words: set[str]) -> bool:
    plant = bool(words & PLANT_WORDS)
    if diet in (Diet.vegan, Diet.vegetarian) and words & MEAT:
        return True
    if diet in (Diet.vegan, Diet.dairy_free) and words & DAIRY and not plant:
        return True
    if diet == Diet.vegan and words & {"egg", "honey", "mayonnaise"}:
        return True
    if diet == Diet.gluten_free:
        if words & GLUTEN and not plant:
            return True
        if {"soy", "sauce"} <= words:
            return True
    return False


def check(answer: dict, request: AIRequest) -> Check:
    result = Check()
    names = [clean_name(i.get("name", "")) for i in answer.get("ingredients", [])]
    names = [n for n in names if n]

    if request.mode == Mode.ingredients:
        groceries = [g.name for g in request.groceries]
        result.uses = [g for g in groceries if any(names_match(g, n) for n in names)]
        result.extras = [
            n for n in names if not is_pantry(n) and not any(names_match(g, n) for g in groceries)
        ]
        needed = min(MIN_USED, len(groceries))
        if result.extras:
            result.problems.append(
                f"It uses {', '.join(result.extras)}, which the user does not have."
            )
        if len(result.uses) < needed:
            result.problems.append(f"It uses only {len(result.uses)} of the user's ingredients.")
        missing_flagged = [
            g.name for g in request.groceries if g.flagged and g.name not in result.uses
        ]
        if missing_flagged:
            result.problems.append(f"It does not use {', '.join(missing_flagged)}.")

    for diet in request.diets:
        breaking = [n for n in names if _breaks(diet, _words(n))]
        if breaking:
            result.problems.append(f"{', '.join(breaking)} is not {diet.value}.")

    nutrition = answer.get("nutrition") or {}
    carbs = nutrition.get("carbs")
    if isinstance(carbs, (int, float)):
        if Diet.keto in request.diets and carbs > 20:
            result.problems.append(f"It has {carbs} g carbs per serving; keto allows 20 g.")
        elif Diet.low_carb in request.diets and carbs > 35:
            result.problems.append(f"It has {carbs} g carbs per serving; low-carb allows 35 g.")
    calories = nutrition.get("calories")
    if (
        request.max_calories
        and isinstance(calories, (int, float))
        and calories > request.max_calories * 1.1
    ):
        result.problems.append(
            f"It has {calories} kcal per serving; the limit is {request.max_calories}."
        )
    minutes = answer.get("ready_in_minutes")
    if request.quick and isinstance(minutes, int) and minutes > QUICK_MINUTES:
        result.problems.append(f"It takes {minutes} minutes; the limit is {QUICK_MINUTES}.")
    title = str(answer.get("title") or "")
    ignore = grocery_words(request)
    if any(same_name(title, old) or too_similar(title, old, ignore) for old in request.exclude):
        result.problems.append("It is the same dish as before; write a different one.")
    if not answer.get("steps") or not names:
        result.problems.append("It has no ingredients or no steps.")
    return result


# --- Step 1: plan three different dishes in one call ------------------------------------

IDEAS_SCHEMA = {
    "type": "object",
    "properties": {
        "ideas": {
            "type": "array",
            "minItems": 3,
            "maxItems": 3,
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "kind": {"type": "string"},  # pan dish, soup, bake, salad ...
                },
                "required": ["title", "kind"],
            },
        }
    },
    "required": ["ideas"],
}

IDEAS_SYSTEM = (
    "You are an experienced chef who plans menus for home cooks. You suggest dishes that "
    "really fit the request and are clearly different from each other. Answer only with JSON."
)

# Words that say nothing about what the dish is; ignored when comparing titles.
FILLER = {
    "a", "an", "and", "the", "with", "of", "in", "on", "for", "style", "easy", "quick",
    "simple", "cozy", "cosy", "hearty", "winter", "summer", "warm", "warming", "comforting",
    "vegan", "vegetarian", "gluten", "free", "dairy", "keto", "low", "carb", "healthy",
    "homemade", "classic", "delicious", "rich", "creamy", "spicy", "fresh", "light",
}  # fmt: skip


def build_ideas_prompt(request: AIRequest) -> str:
    return "\n".join(
        [
            "Suggest three dishes for this request.",
            *request_lines(request),
            "",
            "The three dishes must be clearly different from each other:",
            (
                "- different kinds of dish (for example one pan or skillet dish, one soup or "
                "stew, one oven bake, salad or bowl), where that fits the request;"
            ),
            "- different main flavours, not the same dish under another name.",
            "Titles: short and plain (2 to 6 words), without diet words like vegan or vegetarian.",
            'kind: one or two words, e.g. "pan dish", "soup", "bake", "salad", "finger food".',
        ]
    )


def grocery_words(request: AIRequest) -> set[str]:
    """In ingredient mode every title names the same groceries; they say nothing about
    whether two dishes differ, so the comparison leaves them out."""
    if request.mode != Mode.ingredients:
        return set()
    return set().union(*(_words(g.name) for g in request.groceries)) if request.groceries else set()


def too_similar(a: str, b: str, ignore: set[str] | frozenset = frozenset()) -> bool:
    """True if two titles name the same dish ("Cozy Winter Stew" ~ "Hearty Vegan Stew")."""
    words_a, words_b = _words(a) - FILLER - ignore, _words(b) - FILLER - ignore
    if not words_a or not words_b:  # only filler or groceries left: compare what is there
        return (_words(a) - FILLER) == (_words(b) - FILLER)
    overlap = len(words_a & words_b) / min(len(words_a), len(words_b))
    return overlap >= 0.6


def pick_ideas(answer: dict, request: AIRequest) -> list[str]:
    """Three usable, different titles, or [] if the plan is not good enough."""
    titles, kinds = [], []
    ignore = grocery_words(request)
    for item in answer.get("ideas") or []:
        title = str((item or {}).get("title") or "").strip()[:120]
        kind = str((item or {}).get("kind") or "").strip().lower()
        if not title:
            continue
        if any(too_similar(title, t, ignore) for t in titles):
            continue
        if any(too_similar(title, old, ignore) for old in request.exclude):
            continue
        titles.append(title)
        kinds.append(kind)
    if len(titles) < 3:
        return []
    # Three stews with different names are still three stews.
    if kinds[0] and kinds.count(kinds[0]) == 3 and request.mode == Mode.ingredients:
        return []
    return titles[:3]


async def plan_ideas(request: AIRequest) -> list[str]:
    messages = [
        {"role": "system", "content": IDEAS_SYSTEM},
        {"role": "user", "content": build_ideas_prompt(request)},
    ]
    for attempt in range(1, TRIES + 1):
        answer = await _chat(messages, schema=IDEAS_SCHEMA)
        ideas = pick_ideas(answer, request)
        log.info("AI ideas try %d: %s -> %s", attempt, answer.get("ideas"), ideas or "not usable")
        if ideas:
            return ideas
        messages += [
            {"role": "assistant", "content": json.dumps(answer)},
            {
                "role": "user",
                "content": "These are too similar or repeat earlier dishes. Suggest three "
                "clearly different dishes of different kinds.",
            },
        ]
    return []


# --- Step 2: write one recipe ------------------------------------------------------------


def feedback(result: Check) -> str:
    return (
        "Your recipe breaks these rules: "
        + " ".join(result.problems)
        + " Write a new recipe that follows all the rules."
    )


def _int(value, low=0, high=100_000) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    value = round(value)
    return value if low <= value <= high else None


def to_recipe(answer: dict, request: AIRequest, result: Check) -> Recipe:
    groceries = [g.name for g in request.groceries] if request.mode == Mode.ingredients else []
    flagged = [g.name for g in request.groceries if g.flagged and g.name in groceries]

    ingredients = []
    for item in answer.get("ingredients", []):
        name = clean_name(item.get("name", ""))
        if not name:
            continue
        mine = any(names_match(g, name) for g in groceries)
        try:
            amount = max(float(item.get("amount") or 0), 0)
        except (TypeError, ValueError):
            amount = 0
        ingredients.append(
            Ingredient(
                name=name,
                amount=amount,
                unit=str(item.get("unit") or ""),
                pantry=bool(groceries) and not mine,
                component=str(item.get("component") or "").strip()[:40] or None,
            )
        )

    appliances = []
    for value in answer.get("appliances", []):
        try:
            appliance = Appliance(value)
        except ValueError:
            continue
        if appliance not in appliances:
            appliances.append(appliance)

    steps = []
    for item in answer.get("steps", []):
        if isinstance(item, str):  # tolerate plain strings
            item = {"title": "", "text": item}
        text = str(item.get("text") or "").strip()
        if text:
            steps.append(
                Step(
                    title=str(item.get("title") or "").strip(),
                    text=text,
                    minutes=_int(item.get("minutes"), 1, 600),
                )
            )

    nutrition = None
    raw = answer.get("nutrition") or {}
    values = {k: _int(raw.get(k), 0, 10_000) for k in ("calories", "protein", "fat", "carbs")}
    if all(v is not None for v in values.values()):
        nutrition = Nutrition(**values)

    if request.mode == Mode.describe:
        servings = _int(answer.get("servings"), 1, 50) or request.servings
    else:
        servings = request.servings
    difficulty = answer.get("difficulty")
    uses_flagged = [name for name in result.uses if name in flagged]
    known_diets = {d.value for d in Diet}
    return Recipe(
        id=-1,  # AI recipes have no database id
        title=str(answer.get("title") or "Recipe from your fridge").strip(),
        servings=servings,
        ingredients=ingredients,
        steps=[s.text for s in steps],
        appliances=appliances,
        uses=result.uses,
        uses_flagged=uses_flagged,
        flagged_count=len(uses_flagged),
        ready_in_minutes=_int(answer.get("ready_in_minutes"), 1, 1440),
        ai=True,
        description=str(answer.get("description") or "").strip() or None,
        prep_minutes=_int(answer.get("prep_minutes"), 0, 1440),
        cook_minutes=_int(answer.get("cook_minutes"), 0, 1440),
        chef_note=str(answer.get("chef_note") or "").strip() or None,
        difficulty=difficulty if difficulty in DIFFICULTIES else None,
        cuisine=str(answer.get("cuisine") or "").strip() or None,
        diet_tags=[t for t in answer.get("diet_tags", []) if t in known_diets],
        nutrition=nutrition,
        step_details=steps,
        tips=[str(t).strip() for t in answer.get("tips", []) if str(t).strip()][:4],
        storage=str(answer.get("storage") or "").strip() or None,
    )


def chat_body(messages: list[dict], schema: dict | None = None) -> dict:
    return {
        "model": settings.ollama_model,
        "messages": messages,
        "format": schema or SCHEMA,
        "stream": False,
        "keep_alive": settings.ollama_keep_alive,  # stay loaded between recipes
        "options": {"temperature": 0.6, "num_ctx": settings.ollama_num_ctx},
    }


async def _chat(messages: list[dict], schema: dict | None = None) -> dict:
    """One call to Ollama's /api/chat. Returns the parsed JSON answer."""
    url = f"{settings.ollama_url.rstrip('/')}/api/chat"
    body = chat_body(messages, schema)
    try:
        async with httpx.AsyncClient(timeout=settings.ollama_timeout_s) as client:
            response = await client.post(url, json=body)
    except httpx.TimeoutException as error:
        raise AIError("timeout") from error
    except httpx.HTTPError as error:  # not running, wrong URL
        raise AIError("unavailable") from error

    if response.status_code == 404:  # model not pulled
        raise AIError("no_model")
    if response.status_code != 200:
        log.warning("Ollama answered HTTP %s: %s", response.status_code, response.text[:200])
        raise AIError("unavailable")
    try:
        answer = json.loads(response.json()["message"]["content"])
    except (ValueError, KeyError, TypeError) as error:
        raise AIError("bad_answer") from error
    if not isinstance(answer, dict):
        raise AIError("bad_answer")
    return answer


async def warm_up() -> None:
    """Load the model without generating anything, so the first recipe starts faster."""
    url = f"{settings.ollama_url.rstrip('/')}/api/generate"
    body = {
        "model": settings.ollama_model,
        "keep_alive": settings.ollama_keep_alive,
        "options": {"num_ctx": settings.ollama_num_ctx},  # load it with the size we use
    }
    try:
        async with httpx.AsyncClient(timeout=settings.ollama_timeout_s) as client:
            await client.post(url, json=body)
    except httpx.HTTPError as error:  # not running yet; the recipe request will say so
        log.info("AI warm-up skipped: %s", type(error).__name__)


async def generate(request: AIRequest) -> GenerateResponse:
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": build_prompt(request)},
    ]
    result = Check()
    try:
        for attempt in range(1, TRIES + 1):
            answer = await _chat(messages)
            result = check(answer, request)
            log.info(
                "AI try %d: '%s' problems: %s", attempt, answer.get("title"), result.problems or "-"
            )
            if result.ok:
                return GenerateResponse(recipes=[to_recipe(answer, request, result)])
            messages += [
                {"role": "assistant", "content": json.dumps(answer)},
                {"role": "user", "content": feedback(result)},
            ]
    except AIError as error:
        message = FAILURES[error.reason].format(model=settings.ollama_model)
        log.warning("AI recipe failed (%s)", error.reason)
        return GenerateResponse(recipes=[], message=message, failed=True)

    if request.mode == Mode.ingredients and result.extras:
        return GenerateResponse(recipes=[], message=NO_AI_RECIPE, also_need=result.extras[:3])
    return GenerateResponse(recipes=[], message=NO_FITTING_RECIPE)
