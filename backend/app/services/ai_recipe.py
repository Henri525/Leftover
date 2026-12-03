"""Recipes written by a local AI model (Ollama).

The user has selected their kitchen basics and appliances (FR-1 to FR-3) and entered their
groceries with quantity and unit (FR-5 to FR-8). Every recipe may use only those groceries
plus the selected basics (FR-11), only the selected appliances (FR-12), at most the entered
quantity of each grocery for the chosen servings (FR-20, FR-26) and, if groceries are
flagged, at least one of them (FR-13).

Options: recipe style (easy weeknight / gourmet), diets, at most 30 minutes, max calories,
an optional wish ("for a birthday party") and titles to avoid ("Try 3 other recipes").

The model has to answer in a fixed JSON shape (Ollama's `format` = JSON schema).
Afterwards the rules are checked in code. If one is broken, the model gets one more
try with the problem named. A model can still write nonsense, so these checks are
what keep the promises the page makes.
"""

import json
import logging
import math
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from app.config import settings
from app.models import (
    AIRequest,
    Appliance,
    Basic,
    Diet,
    GenerateResponse,
    Grocery,
    Ingredient,
    Nutrition,
    Recipe,
    RecipeStyle,
    Step,
)
from app.services.names import FOODS, names_match, same_name
from app.services.pantry import ALL_BASICS, basics_of, is_pantry

log = logging.getLogger(__name__)

MIN_USED = 2  # or all groceries, if the user entered fewer
TRIES = 2  # first answer + one retry with feedback
QUICK_MINUTES = 30
# A retry only starts if the first try was quick enough, so that one answer stays within
# the time limit of NFR-5 (SDD AD-4).
RETRY_WITHIN_S = 30.0

BASIC_TEXT = {
    Basic.oil: "oil",
    Basic.salt: "salt",
    Basic.sugar: "sugar",
    Basic.pepper: "pepper",
    Basic.flour: "flour",
    Basic.butter: "butter",
    Basic.vinegar: "vinegar",
    Basic.water: "water",
    Basic.spices: "dried herbs and spices",
}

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
# Grains that always contain gluten; no other word in the name can make them safe (bug 1:
# "soy wheat noodles" is still wheat).
ALWAYS_GLUTEN = {"wheat", "barley", "rye", "spelt", "semolina", "bulgur", "couscous", "seitan"}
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
NOT_ENOUGH = (
    "The AI needed more of {names} than you have. Enter the real amounts, add more "
    "ingredients or choose fewer servings."
)
WRONG_UNIT = (
    "The AI kept giving {names} in another unit than the one you entered ({units}). "
    "Try again, or enter {it} in {other} instead."
)
NO_APPLIANCE = (
    "The AI kept writing recipes that need {appliances}, which you did not select in your "
    "kitchen. Try again, or select {it} if you have {it}."
)
TOO_BIG = (
    "The AI kept using far too much {names} per serving. Please try again, or enter a "
    "smaller amount."
)
NO_FITTING_RECIPE = (
    "The AI could not write a recipe that fits all your settings. Try again or loosen one."
)
NO_PASSING_RECIPE = "The AI could not write a recipe that passes all checks. Please try again."

# Small models like to write "2 tbsp spinach" as a name; the amount has its own field.
LEADING_AMOUNT = re.compile(
    r"^\s*(?:[\d.,/½¼¾⅓⅔]+\s*)+(?:(?:g|kg|ml|l|tsp|tbsp|teaspoons?|tablespoons?|cups?|"
    r"pieces?|pcs|cloves?|pinch(?:es)?|slices?)\b\.?\s*)?(?:of\s+)?",
    re.IGNORECASE,
)


def clean_name(name: str) -> str:
    """The ingredient name without a leading amount, text in brackets and alternatives:
    "pasta (500g) or other grains" -> "pasta" (F-7)."""
    name = LEADING_AMOUNT.sub("", str(name))
    name = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", name)
    name = re.split(r"\s+or\s+|/", name, maxsplit=1)[0]
    return re.sub(r"\s+", " ", name).strip(" ,.-") or str(name).strip()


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
    short: list[str] = field(default_factory=list)  # groceries it needs more of than entered
    appliances: list[str] = field(default_factory=list)  # needed but not selected (D-12)
    portions: list[str] = field(default_factory=list)  # far more than a portion per serving
    units: list[str] = field(default_factory=list)  # groceries given in another kind of unit
    problems: list[str] = field(default_factory=list)  # every broken rule, for the retry

    @property
    def ok(self) -> bool:
        return not self.problems


def selected_basics(request: AIRequest) -> set[Basic]:
    """The basics the recipe may use: the selected ones (all if none were sent), without
    those the chosen diets forbid."""
    basics = set(ALL_BASICS if request.basics is None else request.basics)
    if Diet.vegan in request.diets or Diet.dairy_free in request.diets:
        basics.discard(Basic.butter)
    if Diet.gluten_free in request.diets:
        basics.discard(Basic.flour)
    if Diet.keto in request.diets:
        basics.discard(Basic.sugar)
    return basics


def selected_appliances(request: AIRequest) -> set[Appliance]:
    return set(Appliance) if request.appliances is None else set(request.appliances)


def pantry_text(request: AIRequest) -> str:
    items = [BASIC_TEXT[b] for b in Basic if b in selected_basics(request)]
    return _and(items) if items else "none"


def _and(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _a(word: str) -> str:
    return f"an {word}" if word[0] in "aeiou" else f"a {word}"


def _number(value: float) -> str:
    return f"{value:g}"


def amount_text(grocery: Grocery) -> str:
    return f"{_number(grocery.quantity)} {grocery.unit.value}"


# What the model is told when an appliance is missing (D-11).
NO_APPLIANCE_RULE = {
    Appliance.stove: "There is no stove: nothing cooked on the stove, in a pan or in a pot.",
    Appliance.oven: "There is no oven: nothing baked or roasted in the oven.",
    Appliance.pan: "There is no pan: nothing fried, sauteed or cooked in a pan or skillet.",
    Appliance.pot: "There is no pot: no soup, stew or anything boiled.",
    Appliance.microwave: "There is no microwave.",
    Appliance.blender: "There is no blender: nothing blended or pureed.",
}


def request_lines(request: AIRequest) -> list[str]:
    """What the user has and wants, with all options. Shared by the ideas prompt and the
    recipe prompt, so both follow the same rules."""
    flagged = [g.name for g in request.groceries if g.flagged]
    needed = min(MIN_USED, len(request.groceries))
    appliances = [a.value for a in Appliance if a in selected_appliances(request)]
    lines = [
        f"Servings: {request.servings}.",
        "Ingredients the user has, with the most that may be used: "
        + ", ".join(f"{g.name} (up to {amount_text(g)})" for g in request.groceries)
        + ".",
    ]
    if flagged:
        lines.append(f"Use at least one of these, they go off soon: {', '.join(flagged)}.")
    lines += [
        f"Kitchen basics the user has: {pantry_text(request)}.",
        (
            "Use only the user's ingredients and these basics. Nothing else: no other "
            "vegetables, fruit, dairy, cheese, sauces, fresh herbs or meat."
        ),
        f"Use at least {needed} of the user's ingredients, more if it makes a good dish.",
        (
            "These amounts are upper limits, not amounts to use up. Use normal portions for "
            f"{request.servings} serving(s) and leave the rest in the fridge. Per serving about: "
            "75 g raw rice, pasta or other grains; 1 to 2 eggs; 100 to 150 g meat or fish; "
            "100 to 200 g vegetables."
        ),
        (
            "Rice, pasta and grains are raw unless the user wrote cooked: boil or simmer them "
            "first (in a pot)."
        ),
        f"Appliances the user has: {', '.join(appliances) or 'none'}. Use no other appliance.",
    ]
    have = selected_appliances(request)
    lines += [NO_APPLIANCE_RULE[a] for a in NO_APPLIANCE_RULE if a not in have]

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
    if request.brief.strip():
        lines += [
            (
                "The user adds this wish. Follow it where the rules above allow; it never "
                "allows other ingredients or appliances and never changes the language "
                "(always English):"
            ),
            f'"""{request.brief.strip()}"""',
        ]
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
            "with unit \"piece\". The user's ingredients in the user's unit (if the user has "
            '"eggs (4 piece)", write eggs in piece).'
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
        (
            "- appliances: every appliance the steps use (a pan or pot also needs the stove). "
            "diet_tags: only the ones that are true."
        ),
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
        if words & ALWAYS_GLUTEN:
            return True
        if words & GLUTEN and not plant:
            return True
        if {"soy", "sauce"} <= words:
            return True
    return False


# --- Appliances (FR-12, FR-17) ---------------------------------------------------------
# The model's own list of appliances is often incomplete ("stove" for a dish fried in a pan),
# so they are also read from the steps.
APPLIANCE_WORDS = {
    Appliance.oven: r"\boven\b|\bbak(?:e|ed|es|ing)\b|\bpreheat|\broast(?:ed|ing)?\b|\bbroil",
    Appliance.microwave: r"\bmicrowav",
    Appliance.blender: r"\bblender\b|\bfood processor\b|\bblitz|\bpur[ée]e\b",
    Appliance.pan: r"\bpan\b|\bskillet\b|\bwok\b|\bfr(?:y|ied|ying)\b|\bsaut[ée]|\bsear",
    Appliance.pot: r"\bpot\b|\bsaucepan\b|\bboil(?:ing)?\b",
    Appliance.stove: r"\bstove\b|\bhob\b|\bheat\b|\bsimmer",
}
# Dishes that need an oven, recognised from the planned title or kind.
OVEN_DISHES = re.compile(
    r"\bbak(?:e|ed)\b|\bbake\b|\boven\b|\broast(?:ed)?\b|\bgratin\b|\bcasserole\b|\btraybake\b"
    r"|\blasagn|\bmuffins?\b|\bcake\b|\bpie\b|\bquiche\b|\bcrumble\b",
    re.IGNORECASE,
)
# Dishes that need a pan or a pot, recognised from the planned title or kind (D-11).
PAN_DISHES = re.compile(
    r"\bpan\b|\bskillet\b|\bstir[- ]?fr|\bfr(?:y|ied|itter)|\bpancakes?\b|\bomelet"
    r"|\bfrittata\b|\bsaut[ée]|\bhash\b|\bquesadilla|\bscramble",
    re.IGNORECASE,
)
POT_DISHES = re.compile(
    r"\bsoups?\b|\bstews?\b|\bboiled\b|\bporridge\b|\bcongee\b|\bchowder\b|\bbroth\b"
    r"|\brisotto\b|\bcurry\b",
    re.IGNORECASE,
)


def missing_for_dish(title: str, kind: str, have: set[Appliance]) -> list[Appliance]:
    """The appliances a planned dish obviously needs but the user has not selected."""
    text = f"{title} {kind}"
    needs = set()
    if OVEN_DISHES.search(text):
        needs.add(Appliance.oven)
    if PAN_DISHES.search(text):
        needs |= {Appliance.pan, Appliance.stove}
    if POT_DISHES.search(text):
        needs |= {Appliance.pot, Appliance.stove}
    return [a for a in Appliance if a in needs and a not in have]


def _step_text(answer: dict) -> str:
    parts = []
    for item in answer.get("steps") or []:
        if isinstance(item, str):
            parts.append(item)
        elif isinstance(item, dict):
            parts += [str(item.get("title") or ""), str(item.get("text") or "")]
    return " ".join(parts).lower()


def needed_appliances(answer: dict) -> list[Appliance]:
    """The appliances a recipe needs: the model's list plus what the steps show."""
    found = set()
    for value in answer.get("appliances") or []:
        try:
            found.add(Appliance(value))
        except ValueError:
            continue
    text = _step_text(answer)
    found |= {a for a, pattern in APPLIANCE_WORDS.items() if re.search(pattern, text)}
    if found & {Appliance.pan, Appliance.pot}:
        found.add(Appliance.stove)  # a pan or pot is used on the stove
    return [a for a in Appliance if a in found]


# --- Quantities (FR-20, FR-26, FR-45) ----------------------------------------------------
# Weight and volume are compared as one measure (1 ml counts as 1 g); pieces only with pieces.
UNITS = {
    **dict.fromkeys(("g", "gr", "gram", "grams"), ("amount", 1.0)),
    **dict.fromkeys(("kg", "kilogram", "kilograms"), ("amount", 1000.0)),
    **dict.fromkeys(
        ("ml", "milliliter", "milliliters", "millilitre", "millilitres"), ("amount", 1.0)
    ),
    **dict.fromkeys(("cl",), ("amount", 10.0)),
    **dict.fromkeys(("dl",), ("amount", 100.0)),
    **dict.fromkeys(("l", "liter", "liters", "litre", "litres"), ("amount", 1000.0)),
    **dict.fromkeys(("tsp", "teaspoon", "teaspoons"), ("amount", 5.0)),
    **dict.fromkeys(("tbsp", "tablespoon", "tablespoons"), ("amount", 15.0)),
    **dict.fromkeys(("cup", "cups"), ("amount", 240.0)),
    **dict.fromkeys(
        ("piece", "pieces", "pc", "pcs", "whole", "large", "medium", "small", ""), ("piece", 1.0)
    ),
}


def to_measure(amount: float, unit: str) -> tuple[str, float] | None:
    """(measure, amount in g/ml or pieces), or None for units like "pinch" or "clove"."""
    known = UNITS.get(unit.strip().lower().rstrip("."))
    return (known[0], amount * known[1]) if known else None


def grocery_for(name: str, groceries: list[Grocery]) -> Grocery | None:
    """The user's grocery an ingredient of the recipe stands for. A basic named on its own
    ("pepper", "oil") is the basic, not a grocery that merely contains the word ("bell
    pepper", "chili oil"), unless the user entered exactly that name (D-13)."""
    for grocery in groceries:
        if same_name(grocery.name, name):
            return grocery
    if basics_of(name):
        return None
    return next((g for g in groceries if names_match(g.name, name)), None)


def quantity_problems(answer: dict, request: AIRequest) -> list[str]:
    """Every grocery the recipe needs more of than the user entered. The recipe is written
    for the chosen servings, so its amounts are compared directly (FR-26)."""
    used: dict[str, float] = {}
    problems: list[str] = []
    for item in answer.get("ingredients") or []:
        name = clean_name(item.get("name", ""))
        grocery = grocery_for(name, request.groceries) if name else None
        if grocery is None:
            continue
        try:
            amount = float(item.get("amount") or 0)
        except (TypeError, ValueError):
            amount = 0
        if amount <= 0:  # "to taste"
            continue
        measure = to_measure(amount, str(item.get("unit") or ""))
        have = to_measure(grocery.quantity, grocery.unit.value)
        if measure is None or measure[0] != have[0]:
            problems.append(
                f"Give {name} in {grocery.unit.value}, the unit the user counts {grocery.name} in."
            )
            continue
        used[grocery.name] = used.get(grocery.name, 0) + measure[1]

    for grocery in request.groceries:
        if grocery.name not in used:
            continue
        measure, have = to_measure(grocery.quantity, grocery.unit.value)
        if used[grocery.name] > have * 1.001:
            factor = UNITS[grocery.unit.value][1]
            needs = _number(round(used[grocery.name] / factor, 2))
            problems.append(
                f"It uses {needs} {grocery.unit.value} {grocery.name}, but the user has only "
                f"{amount_text(grocery)}."
            )
    return problems


# --- Portions per serving -----------------------------------------------------------------
# Generous upper limits (about three times a normal portion), so that a recipe does not put all of
# the user's rice into one serving. Weight in g (1 ml counts as 1 g), eggs in pieces.
PORTION_GRAINS = re.compile(
    r"\b(rice|pasta|spaghetti|penne|macaroni|noodles?|couscous|quinoa|bulgur|oats?|barley"
    r"|polenta|lentils?)\b"
)
PORTION_MEAT = re.compile(
    r"\b(chicken|beef|pork|lamb|turkey|veal|fish|salmon|tuna|cod|shrimps?|prawns?|mince"
    r"|sausages?|bacon|ham|steak)\b"
)
PORTION_EGGS = re.compile(r"\beggs?\b")


def portion_limit(name: str) -> tuple[str, float] | None:
    """(measure, most per serving) for the foods that small models overuse, else None."""
    name = name.lower()
    if "stock" in name or "broth" in name or "sauce" in name or "powder" in name:
        return None
    if PORTION_GRAINS.search(name):
        return ("amount", 500.0 if "cooked" in name else 250.0)
    if PORTION_MEAT.search(name):
        return ("amount", 300.0)
    if PORTION_EGGS.search(name) and "yolk" not in name and "white" not in name:
        return ("piece", 4.0)
    return None


def portion_problems(answer: dict, request: AIRequest) -> list[tuple[str, str]]:
    """(ingredient, problem) for every ingredient far above a normal portion per serving."""
    problems = []
    for item in answer.get("ingredients") or []:
        name = clean_name(item.get("name", ""))
        limit = portion_limit(name) if name else None
        if limit is None:
            continue
        try:
            amount = float(item.get("amount") or 0)
        except (TypeError, ValueError):
            continue
        measure = to_measure(amount, str(item.get("unit") or ""))
        if measure is None or measure[0] != limit[0]:
            continue
        per_serving = measure[1] / request.servings
        if per_serving > limit[1]:
            unit = "g" if limit[0] == "amount" else "piece"
            text = (
                f"It uses {_number(round(per_serving))} {unit} {name} per serving, far more "
                f"than a normal portion (at most {_number(limit[1])} {unit}). Use less; the "
                "user does not have to use up everything."
            )
            problems.append((name, text))
    return problems


# --- All rules ---------------------------------------------------------------------------


def extras_in(names: list[str], request: AIRequest) -> list[str]:
    """Ingredients that are neither the user's groceries nor selected basics (FR-11)."""
    basics = selected_basics(request)
    return [
        n for n in names if grocery_for(n, request.groceries) is None and not is_pantry(n, basics)
    ]


def _positive(value) -> bool:
    """True for an amount above 0 ("0 eggs", "-1" and "to taste" are no use of a grocery)."""
    if isinstance(value, bool):
        return False
    try:
        return float(value) > 0
    except (TypeError, ValueError):
        return False


def usable_steps(answer: dict) -> list[dict]:
    """The steps with real text, as {"title", "text", "minutes"}; blank ones are dropped
    (bug 5). Plain strings are accepted as steps without title."""
    steps = []
    for item in answer.get("steps") or []:
        if isinstance(item, str):
            item = {"title": "", "text": item}
        if not isinstance(item, dict):
            continue
        text = str(item.get("text") or "").strip()
        if text:
            title = str(item.get("title") or "").strip()
            steps.append({"title": title, "text": text, "minutes": item.get("minutes")})
    return steps


# Foods that the cooking steps may name; words that are also verbs ("mince", "toast") are
# left out, so "mince the garlic" is not read as minced meat.
STEP_FOODS = (FOODS | MEAT | DAIRY | GLUTEN) - {"mince", "toast", "cream", "squash", "jam"}


# Herbs: a basic when dried, a grocery when fresh ("garnish with fresh herbs", D-15).
HERBS = {
    "herb", "basil", "parsley", "coriander", "cilantro", "dill", "chive", "mint", "thyme",
    "rosemary", "sage", "oregano", "marjoram",
}  # fmt: skip


def foods_in_text(text: str, listed: set[str], request: AIRequest) -> list[str]:
    """Foods a text names that are neither in `listed` nor available to the user."""
    have = set().union(*(_words(g.name) for g in request.groceries))
    basics = selected_basics(request)
    found = []
    words = [_singular(w) for w in re.findall(r"[a-zà-ÿ]+", text.lower())]
    for i, word in enumerate(words):
        fresh_herb = word in HERBS and i > 0 and words[i - 1] == "fresh"
        if not (word in STEP_FOODS or fresh_herb):
            continue
        if word in listed or word in have or word in found:
            continue
        phrase = " ".join(words[i : i + 2])  # "olive oil", "rice vinegar"
        if fresh_herb:
            phrase = f"fresh {word}"
        elif is_pantry(word, basics) or is_pantry(phrase, basics):
            continue
        found.append(phrase if fresh_herb else word)
    return found


def step_foods(answer: dict, request: AIRequest) -> list[str]:
    """Foods the steps tell the user to add that are neither in the ingredient list nor
    available (bug 2): "Stir in the bacon" when only eggs and rice are listed."""
    listed = set()
    for item in answer.get("ingredients") or []:
        listed |= _words(clean_name(item.get("name", "")))
    found = []
    for step in usable_steps(answer):
        for food in foods_in_text(step["text"], listed, request):
            if food not in found:
                found.append(food)
    return found


# Words that show German text (F-9: the wish "Antworte nur auf Deutsch" must not switch the
# language). A simple check, not real language detection.
GERMAN_WORDS = {
    "und", "mit", "für", "oder", "nach", "dem", "den", "einem", "einer", "zum", "zur", "auf",
    "ist", "sind", "bis", "dann", "ein", "eine", "nicht", "geben", "hinzufügen", "minuten",
}  # fmt: skip


def not_english(answer: dict, request: AIRequest) -> bool:
    """True if the title, description or steps look German. Words of the user's own
    groceries ("müsli") do not count."""
    own = set().union(*(_words(g.name) for g in request.groceries))
    texts = [str(answer.get("title") or ""), str(answer.get("description") or "")]
    texts += [s["text"] for s in usable_steps(answer)]
    words = {w for t in texts for w in re.findall(r"[a-zäöüßà-ÿ]+", t.lower())} - own
    return bool(words & GERMAN_WORDS) or any(re.search(r"[äöüß]", w) for w in words)


def check(answer: dict, request: AIRequest) -> Check:
    result = Check()
    rows = [i for i in answer.get("ingredients") or [] if isinstance(i, dict)]
    names = [n for n in (clean_name(i.get("name", "")) for i in rows) if n]

    groceries = [g.name for g in request.groceries]
    # Only an ingredient with an amount above 0 uses a grocery (bug 4: "0 eggs" is no egg).
    measured = [clean_name(i.get("name", "")) for i in rows if _positive(i.get("amount"))]
    mine = {g.name for g in (grocery_for(n, request.groceries) for n in measured if n) if g}
    result.uses = [g for g in groceries if g in mine]
    result.extras = extras_in(names, request)
    needed = min(MIN_USED, len(groceries))
    if result.extras:
        result.problems.append(f"It uses {', '.join(result.extras)}, which the user does not have.")
    if len(result.uses) < needed:
        result.problems.append(f"It uses only {len(result.uses)} of the user's ingredients.")
    flagged = [g.name for g in request.groceries if g.flagged]
    if flagged and not set(flagged) & set(result.uses):  # FR-13: at least one
        result.problems.append(f"It uses none of {', '.join(flagged)}; use at least one.")
    for name, problem in portion_problems(answer, request):
        result.portions.append(name)
        result.problems.append(problem)
    for problem in quantity_problems(answer, request):
        result.problems.append(problem)
        result.units += [
            g.name for g in request.groceries if problem.endswith(f" counts {g.name} in.")
        ]
        result.short += [
            g.name for g in request.groceries if f" {g.name}, but the user has" in problem
        ]
    missing = [a.value for a in needed_appliances(answer) if a not in selected_appliances(request)]
    if missing:
        result.appliances += missing
        result.problems.append(
            f"It needs {', '.join(missing)}, which the user does not have. Cook it without."
        )

    title = str(answer.get("title") or "")
    listed = set().union(*(_words(n) for n in names))  # the rows are checked above
    in_title = foods_in_text(title, listed, request)  # F-10: "Ricotta Pancake" needs ricotta
    if in_title:
        result.extras += [f for f in in_title if f not in result.extras]
        result.problems.append(
            f"The title names {', '.join(in_title)}, which the user does not have."
        )
    if not_english(answer, request):  # F-9
        result.problems.append("Write the whole recipe in English.")

    in_steps = step_foods(answer, request)
    if in_steps:
        result.extras += [f for f in in_steps if f not in result.extras]
        result.problems.append(
            f"The steps add {', '.join(in_steps)}, which is not in the ingredients and the "
            "user does not have it."
        )

    step_words = [w for s in usable_steps(answer) for w in _words(s["text"])]
    for diet in request.diets:
        breaking = [n for n in names if _breaks(diet, _words(n))]
        breaking += [w for w in step_words if w in STEP_FOODS and _breaks(diet, {w})]
        if breaking:
            breaking = list(dict.fromkeys(breaking))
            result.problems.append(f"{', '.join(breaking)} is not {diet.value}.")

    nutrition = answer.get("nutrition") or {}
    carbs = nutrition.get("carbs")
    if isinstance(carbs, (int, float)):
        if Diet.keto in request.diets and carbs > 20:
            result.problems.append(f"It has {carbs} g carbs per serving; keto allows 20 g.")
        elif Diet.low_carb in request.diets and carbs > 35:
            result.problems.append(f"It has {carbs} g carbs per serving; low-carb allows 35 g.")
    calories = nutrition.get("calories")
    if request.max_calories:  # a hard cap (bug 6): no tolerance, no missing estimate
        usable = (
            isinstance(calories, (int, float))
            and not isinstance(calories, bool)
            and math.isfinite(calories)
            and calories >= 0
        )
        if not usable:
            result.problems.append(
                f"It has no calorie estimate per serving; give one (at most "
                f"{request.max_calories} kcal)."
            )
        elif calories > request.max_calories:
            result.problems.append(
                f"It has {calories} kcal per serving; the limit is {request.max_calories}."
            )
    minutes = answer.get("ready_in_minutes")
    if request.quick and isinstance(minutes, int) and minutes > QUICK_MINUTES:
        result.problems.append(f"It takes {minutes} minutes; the limit is {QUICK_MINUTES}.")
    ignore = grocery_words(request)
    if any(same_name(title, old) or too_similar(title, old, ignore) for old in request.exclude):
        result.problems.append("It is the same dish as before; write a different one.")
    if not usable_steps(answer) or not names:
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
                    # checked against the fridge before any recipe is written (D-6)
                    "ingredients": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["title", "kind", "ingredients"],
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
    have = selected_appliances(request)
    stove = Appliance.stove in have
    kinds = [
        *(["one pan or skillet dish"] if stove and Appliance.pan in have else []),
        *(["one soup or stew"] if stove and Appliance.pot in have else []),
        *(["one oven bake"] if Appliance.oven in have else []),
        "salad or bowl",
    ]
    return "\n".join(
        [
            "Suggest three dishes for this request.",
            *request_lines(request),
            "",
            "The three dishes must be clearly different from each other:",
            (
                f"- different kinds of dish (for example {', '.join(kinds)}), where that fits "
                "the request and the appliances;"
            ),
            "- different main flavours, not the same dish under another name.",
            (
                "Plan only dishes that can be cooked with the user's ingredients, basics and "
                "appliances alone. A dish that usually needs something else (a tortilla, sour "
                "cream, fresh herbs, a sauce) is not possible: choose another dish."
            ),
            "Titles: short and plain (2 to 6 words), without diet words like vegan or vegetarian.",
            'kind: one or two words, e.g. "pan dish", "soup", "bake", "salad", "finger food".',
            "ingredients: every ingredient the dish needs, short names without amounts.",
        ]
    )


def grocery_words(request: AIRequest) -> set[str]:
    """Every title names the same groceries; they say nothing about whether two dishes
    differ, so the comparison leaves them out."""
    return set().union(*(_words(g.name) for g in request.groceries)) if request.groceries else set()


def too_similar(a: str, b: str, ignore: set[str] | frozenset = frozenset()) -> bool:
    """True if two titles name the same dish ("Cozy Winter Stew" ~ "Hearty Vegan Stew")."""
    words_a, words_b = _words(a) - FILLER - ignore, _words(b) - FILLER - ignore
    if not words_a or not words_b:  # only filler or groceries left: compare what is there
        return (_words(a) - FILLER) == (_words(b) - FILLER)
    overlap = len(words_a & words_b) / min(len(words_a), len(words_b))
    return overlap >= 0.6


@dataclass
class Plan:
    ideas: list[str] = field(default_factory=list)  # usable, different dishes (up to three)
    problems: list[str] = field(default_factory=list)  # why planned dishes were refused
    extras: list[str] = field(default_factory=list)  # what refused dishes also need


def pick_ideas(answer: dict, request: AIRequest) -> Plan:
    """The planned dishes that fit the fridge, the basics and the appliances, without
    repeats. Fewer than three is possible; the reasons are kept for the retry."""
    plan, kinds = Plan(), []
    ignore = grocery_words(request)
    have = selected_appliances(request)
    for item in answer.get("ideas") or []:
        item = item if isinstance(item, dict) else {}
        title = str(item.get("title") or "").strip()[:120]
        kind = str(item.get("kind") or "").strip().lower()
        if not title:
            continue
        needs = [clean_name(str(n)) for n in item.get("ingredients") or [] if str(n).strip()]
        extras = extras_in([n for n in needs if n], request)
        # F-10: the title counts too ("Ricotta und Spinat Pancake" without ricotta)
        named = set().union(*(_words(e) for e in extras))
        extras += [f for f in foods_in_text(title, set(), request) if f not in named]
        if extras:
            plan.problems.append(
                f"{title} needs {', '.join(extras)}, which the user does not have."
            )
            plan.extras += [e for e in extras if e not in plan.extras]
            continue
        missing = missing_for_dish(title, kind, have)
        if missing:  # D-11: not only the oven
            needs = _and([_a(a.value) for a in missing])
            plan.problems.append(f"{title} needs {needs}, which the user does not have.")
            continue
        if any(too_similar(title, t, ignore) for t in plan.ideas):
            plan.problems.append(f"{title} is the same dish as another one.")
            continue
        if any(too_similar(title, old, ignore) for old in request.exclude):
            plan.problems.append(f"{title} was suggested before.")
            continue
        plan.ideas.append(title)
        kinds.append(kind)
    plan.ideas = plan.ideas[:3]
    # Three stews with different names are still three stews.
    if len(plan.ideas) == 3 and kinds[0] and kinds.count(kinds[0]) == 3:
        plan.problems.append("All three are the same kind of dish.")
        plan.ideas = plan.ideas[:1]
    return plan


async def plan_ideas(request: AIRequest) -> Plan:
    messages = [
        {"role": "system", "content": IDEAS_SYSTEM},
        {"role": "user", "content": build_ideas_prompt(request)},
    ]
    best = Plan()
    started = time.monotonic()
    for attempt in range(1, TRIES + 1):
        answer = await _chat(messages, schema=IDEAS_SCHEMA)
        plan = pick_ideas(answer, request)
        log.info(
            "AI ideas try %d: %s -> %s %s", attempt, answer.get("ideas"), plan.ideas, plan.problems
        )
        if len(plan.ideas) > len(best.ideas) or not best.ideas:
            best = Plan(plan.ideas, plan.problems, plan.extras or best.extras)
        if len(plan.ideas) == 3 or time.monotonic() - started > RETRY_WITHIN_S:
            break
        messages += [
            {"role": "assistant", "content": json.dumps(answer)},
            {
                "role": "user",
                "content": " ".join(plan.problems)
                + " Suggest three dishes again that follow all the rules and are clearly "
                "different from each other.",
            },
        ]
    return best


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
    flagged = [g.name for g in request.groceries if g.flagged]

    ingredients = []
    for item in answer.get("ingredients", []):
        name = clean_name(item.get("name", ""))
        if not name:
            continue
        mine = grocery_for(name, request.groceries) is not None
        try:
            amount = max(float(item.get("amount") or 0), 0)
        except (TypeError, ValueError):
            amount = 0
        ingredients.append(
            Ingredient(
                name=name,
                amount=amount,
                unit=str(item.get("unit") or ""),
                pantry=not mine,
                component=str(item.get("component") or "").strip()[:40] or None,
            )
        )

    appliances = needed_appliances(answer)  # FR-17, from the steps as well

    steps = [
        Step(title=s["title"], text=s["text"], minutes=_int(s["minutes"], 1, 600))
        for s in usable_steps(answer)  # blank steps dropped (bug 5)
    ]

    nutrition = None
    raw = answer.get("nutrition") or {}
    values = {k: _int(raw.get(k), 0, 10_000) for k in ("calories", "protein", "fat", "carbs")}
    if all(v is not None for v in values.values()):
        nutrition = Nutrition(**values)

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
    started = time.monotonic()
    try:
        for attempt in range(1, TRIES + 1):
            if attempt > 1 and time.monotonic() - started > RETRY_WITHIN_S:
                log.info("AI retry skipped: the first try took too long")
                break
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

    if result.extras:
        return GenerateResponse(recipes=[], message=NO_AI_RECIPE, also_need=result.extras[:3])
    if result.short:
        return GenerateResponse(recipes=[], message=NOT_ENOUGH.format(names=_and(result.short[:3])))
    if result.units:  # D-9: name the grocery and its unit, not "your settings"
        names = list(dict.fromkeys(result.units))[:3]
        entered = [next(g.unit.value for g in request.groceries if g.name == n) for n in names]
        it = "it" if len(names) == 1 else "them"
        other = "g" if entered[0] == "piece" else "piece"  # D-10: the other kind of unit
        message = WRONG_UNIT.format(names=_and(names), units=_and(entered), it=it, other=other)
        return GenerateResponse(recipes=[], message=message)
    if result.portions:
        names = _and(list(dict.fromkeys(result.portions))[:3])
        return GenerateResponse(recipes=[], message=TOO_BIG.format(names=names))
    if result.appliances:  # D-12: name the missing appliance
        missing = list(dict.fromkeys(result.appliances))
        it = "it" if len(missing) == 1 else "them"
        needs = _and([_a(a) for a in missing])
        return GenerateResponse(recipes=[], message=NO_APPLIANCE.format(appliances=needs, it=it))
    options = request.diets or request.quick or request.max_calories or request.style != "easy"
    return GenerateResponse(recipes=[], message=NO_FITTING_RECIPE if options else NO_PASSING_RECIPE)
