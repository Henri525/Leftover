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


def _words(name: str) -> set[str]:
    return {_singular(w) for w in re.findall(r"[a-zäöüß]+", name.lower())}


def names_match(a: str, b: str) -> bool:
    """True if all words of the shorter name appear in the longer one.

    "tomatoes" ~ "cherry tomato", "oil" ~ "olive oil", but "egg" !~ "eggplant".
    """
    words_a, words_b = _words(a), _words(b)
    if not words_a or not words_b:
        return False
    shorter, longer = sorted((words_a, words_b), key=len)
    return shorter <= longer


def same_name(a: str, b: str) -> bool:
    """True if both names are the same apart from plural forms and word order."""
    return bool(_words(a)) and _words(a) == _words(b)
