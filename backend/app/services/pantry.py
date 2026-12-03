"""Kitchen basics (SRD FR-2, FR-11, FR-29).

The user selects in the first step which basics they have: oil, salt, sugar, pepper, flour,
butter, vinegar, water (FR-2) and, as a ninth entry, dried herbs and spices. A recipe may
use a selected basic freely; its amount is not checked (FR-29). Everything else a recipe
needs must be on the user's grocery list (FR-11).
"""

import re

from app.models import Basic

# Words that describe a basic without changing what it is ("kosher salt", "extra virgin olive oil").
MODIFIERS = {
    "a", "all", "and", "boiling", "coarse", "cold", "cooking", "cracked", "dried", "extra",
    "fine", "for", "fresh", "freshly", "frying", "granulated", "ground", "hot", "ice", "kosher",
    "light", "of", "or", "plain", "pinch", "purpose", "salted", "sea", "table", "taste", "to",
    "unsalted", "virgin", "warm", "white",
}  # fmt: skip

SPICES = {
    "allspice", "basil", "bay leaf", "bay leave", "cardamom", "cayenne", "cayenne pepper",
    "chili", "chili pepper", "chile", "chilli", "chilli pepper", "red chili flake",
    "chili flake", "chili powder", "chilli flake", "chilli powder", "cinnamon", "clove",
    "coriander", "cumin", "curry powder", "garlic powder", "ginger", "herb", "italian seasoning",
    "marjoram", "nutmeg", "onion powder", "oregano", "paprika", "red pepper flake", "rosemary",
    "sage", "seasoning", "smoked paprika", "spice", "thyme", "turmeric",
    "mixed herb", "mixed spice", "herbes de provence", "dill", "parsley", "chive", "mint",
    # baking basics that sit next to the spices
    "baking powder", "baking soda", "bicarbonate soda", "vanilla", "vanilla extract",
}  # fmt: skip

# What is left after removing the modifiers -> the basics it needs.
BASICS: dict[str, tuple[Basic, ...]] = {
    **{name: (Basic.salt,) for name in ("salt",)},
    "salt pepper": (Basic.salt, Basic.pepper),
    **{
        name: (Basic.pepper,)
        for name in ("pepper", "black pepper", "peppercorn", "black peppercorn")
    },
    **{name: (Basic.sugar,) for name in ("sugar", "brown sugar", "cane sugar", "caster sugar")},
    **{
        name: (Basic.oil,)
        for name in (
            "oil",
            "olive oil",
            "vegetable oil",
            "canola oil",
            "sunflower oil",
            "rapeseed oil",
        )
    },
    **{name: (Basic.flour,) for name in ("flour", "wheat flour")},
    "butter": (Basic.butter,),
    **{
        name: (Basic.vinegar,)
        for name in (
            "vinegar",
            "wine vinegar",
            "red wine vinegar",
            "apple cider vinegar",
            "cider vinegar",
            "balsamic vinegar",
            "rice vinegar",
        )
    },
    "water": (Basic.water,),
    **{name: (Basic.spices,) for name in SPICES},
}

# Herbs, roots and chilies count as basics only when dried or ground, not fresh. Oregano and
# marjoram are nearly always used dried, so they count without the word (D-8).
ONLY_DRIED = {
    "basil", "coriander", "ginger", "rosemary", "sage", "thyme", "dill", "parsley", "chive",
    "mint", "chili", "chili pepper", "chile", "chilli", "chilli pepper",
}  # fmt: skip
# A name made only of these words is the basic itself ("dried herbs and spices").
SPICE_WORDS = {"herb", "spice", "seasoning", "mixed"}

ALL_BASICS = frozenset(Basic)


def _singular(word: str) -> str:
    if word.endswith("ies"):
        return word[:-3] + "y"
    if word.endswith("oes"):
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def basics_of(name: str) -> tuple[Basic, ...]:
    """The basics an ingredient name stands for, or () if it is no basic."""
    words = [_singular(w) for w in re.findall(r"[a-z]+", name.lower())]
    core = " ".join(w for w in words if w not in MODIFIERS)
    if core in ONLY_DRIED and not {"dried", "ground", "flake", "powder"} & set(words):
        return ()
    if core and set(core.split()) <= SPICE_WORDS:
        found = (Basic.spices,)
    else:
        found = BASICS.get(core, ())
    if Basic.spices in found and "fresh" in words:
        return ()  # D-15: fresh herbs are a grocery, not the basic "dried herbs and spices"
    return found


def is_pantry(name: str, selected: frozenset[Basic] | set[Basic] | None = None) -> bool:
    """True if the ingredient is a basic the user has selected (all basics if None)."""
    needs = basics_of(name)
    return bool(needs) and set(needs) <= set(ALL_BASICS if selected is None else selected)
