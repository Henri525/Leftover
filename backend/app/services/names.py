"""Fuzzy matching of ingredient names (plural forms, extra words)."""

import re


def _singular(word: str) -> str:
    if word.endswith("ies"):
        return word[:-3] + "y"
    if word.endswith("oes"):
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _word_list(name: str) -> list[str]:
    return [_singular(w) for w in re.findall(r"[a-zäöüß]+", name.lower())]


def _words(name: str) -> set[str]:
    return set(_word_list(name))


# Words after the food that still mean the same food ("chicken breast", "egg yolks").
SAME_FOOD_AFTER = {
    "breast", "thigh", "fillet", "filet", "leg", "wing", "drumstick", "mince", "yolk", "white",
    "leaf", "leave", "floret", "clove", "piece", "chunk", "slice", "cube", "strip", "half",
    "wedge", "sprig", "stalk",
}  # fmt: skip
# Words before the food that make it a different product ("coconut milk", "cream cheese").
OTHER_FOOD_BEFORE = {
    "almond", "cashew", "coconut", "oat", "peanut", "soy", "soya", "rice", "cream", "sour",
    "egg", "corn", "potato", "tomato",
}  # fmt: skip


def names_match(a: str, b: str) -> bool:
    """True if both names stand for the same food: all words of the shorter name appear in
    the longer one, and the extra words do not turn it into another product.

    "tomatoes" ~ "cherry tomato", "chicken" ~ "chicken breast", "oil" ~ "olive oil";
    but "egg" !~ "eggplant", "chicken" !~ "chicken stock", "milk" !~ "coconut milk",
    "tomato" !~ "tomato paste" (DECIDE-11).
    """
    list_a, list_b = _word_list(a), _word_list(b)
    if not list_a or not list_b:
        return False
    shorter, longer = sorted((list_a, list_b), key=lambda words: len(set(words)))
    if not set(shorter) <= set(longer):
        return False
    head = max(i for i, word in enumerate(longer) if word in shorter)
    for i, word in enumerate(longer):
        if word in shorter:
            continue
        if i > head and word not in SAME_FOOD_AFTER:
            return False  # "chicken stock", "tomato paste", "egg noodles"
        if i < head and word in OTHER_FOOD_BEFORE:
            return False  # "coconut milk", "cream cheese"
    return True


def same_name(a: str, b: str) -> bool:
    """True if both names are the same apart from plural forms and word order."""
    return bool(_words(a)) and _words(a) == _words(b)
