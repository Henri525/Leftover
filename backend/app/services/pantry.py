"""Pantry basics: things we assume every kitchen has, so recipes may use them freely.

Salt, pepper, sugar, oil, flour, butter, vinegar, water (SRD FR-2) plus dried spices
and seasonings. Everything else a recipe needs must be on the user's list (FR-11).
"""

import re

# Words that describe a basic without changing what it is ("kosher salt", "extra virgin olive oil").
MODIFIERS = {
    "a", "all", "and", "boiling", "coarse", "cold", "cooking", "cracked", "dried", "extra",
    "fine", "for", "fresh", "freshly", "frying", "granulated", "ground", "hot", "ice", "kosher",
    "light", "of", "or", "plain", "pinch", "purpose", "salted", "sea", "table", "taste", "to",
    "unsalted", "virgin", "warm", "white",
}  # fmt: skip

# What is left after removing the modifiers must be exactly one of these.
BASICS = {
    # the eight basics of FR-2
    "salt", "pepper", "salt pepper", "black pepper", "peppercorn", "black peppercorn",
    "sugar", "brown sugar", "cane sugar", "caster sugar",
    "oil", "olive oil", "vegetable oil", "canola oil", "sunflower oil", "rapeseed oil",
    "flour", "wheat flour",
    "butter",
    "vinegar", "wine vinegar", "red wine vinegar", "apple cider vinegar", "cider vinegar",
    "balsamic vinegar",
    "water",
    # baking basics that sit next to the flour
    "baking powder", "baking soda", "bicarbonate soda", "vanilla", "vanilla extract",
    # dried spices and seasonings
    "allspice", "basil", "bay leaf", "bay leave", "cardamom", "cayenne", "cayenne pepper",
    "chili flake", "chili powder", "chilli flake", "chilli powder", "cinnamon", "clove",
    "coriander", "cumin", "curry powder", "garlic powder", "ginger", "herb", "italian seasoning",
    "marjoram", "nutmeg", "onion powder", "oregano", "paprika", "red pepper flake", "rosemary",
    "sage", "seasoning", "smoked paprika", "spice", "thyme", "turmeric",
}  # fmt: skip

# Herbs and roots count as pantry only when dried or ground, not fresh.
ONLY_DRIED = {"basil", "coriander", "ginger", "rosemary", "sage", "thyme", "marjoram", "oregano"}

SPICE_AISLE = "spices and seasonings"


def _singular(word: str) -> str:
    if word.endswith("ies"):
        return word[:-3] + "y"
    if word.endswith("oes"):
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def is_pantry(name: str, aisle: str | None = None) -> bool:
    """True if the ingredient is a pantry basic. `aisle` is Spoonacular's supermarket aisle."""
    words = [_singular(w) for w in re.findall(r"[a-z]+", name.lower())]
    core = " ".join(w for w in words if w not in MODIFIERS)

    if core in ONLY_DRIED:
        return "dried" in words or "ground" in words
    if core in BASICS:
        return True
    return (aisle or "").strip().lower() == SPICE_AISLE
