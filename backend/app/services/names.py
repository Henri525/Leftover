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
# Foods, singular. Shared with the recipe checks, which look for them in the cooking steps.
FOODS = {
    # meat and fish
    "chicken", "beef", "pork", "bacon", "ham", "sausage", "lamb", "turkey", "duck", "veal",
    "salami", "prosciutto", "chorizo", "mince", "steak", "meat", "fish", "salmon", "tuna",
    "shrimp", "prawn", "anchovy", "cod", "crab", "pancetta", "meatball", "lobster", "mussel",
    # dairy and eggs
    "milk", "butter", "cheese", "cream", "yogurt", "yoghurt", "ghee", "parmesan", "mozzarella",
    "feta", "ricotta", "mascarpone", "quark", "gruyere", "cheddar", "halloumi", "egg",
    # grains, bread, pasta
    "flour", "bread", "pasta", "noodle", "spaghetti", "wheat", "couscous", "barley", "rice",
    "oat", "quinoa", "bulgur", "semolina", "tortilla", "pita", "cracker", "breadcrumb",
    "panko", "corn", "polenta", "toast",
    # vegetables and legumes
    "tomato", "potato", "onion", "garlic", "carrot", "spinach", "mushroom", "zucchini",
    "courgette", "eggplant", "aubergine", "broccoli", "cauliflower", "cabbage", "lettuce",
    "cucumber", "celery", "leek", "pea", "bean", "lentil", "chickpea", "kale", "avocado",
    "olive", "asparagus", "beetroot", "radish", "squash", "pumpkin", "tofu",
    # fruit, nuts, seeds, sweet
    "apple", "banana", "lemon", "lime", "orange", "berry", "strawberry", "raspberry",
    "blueberry", "cherry", "plum", "grape", "mango", "pineapple", "peach", "pear", "raisin",
    "almond", "hazelnut", "walnut", "cashew", "peanut", "pistachio", "pecan", "macadamia",
    "coconut", "soy", "soya", "sesame", "hemp", "chocolate", "cocoa", "honey", "jam",
}  # fmt: skip
# Food words that, put before another food, only name a kind of it ("cherry tomatoes",
# "olive oil", "cheddar cheese", "basmati rice").
KINDS = {
    "cherry", "plum", "grape", "olive", "cheddar", "mozzarella", "parmesan", "feta",
    "gruyere", "halloumi",
}  # fmt: skip
# Other words before a food that make it a different product ("sweet potato", "sour cream").
OTHER_FOOD_BEFORE = {"sweet", "sour", "ice", "cream", "rice", "egg", "corn", "potato", "tomato"}


def _other_product(word: str) -> bool:
    """True if a word before a food turns it into another product ("hazelnut milk")."""
    if word in OTHER_FOOD_BEFORE:
        return True
    return word in FOODS and word not in KINDS


def names_match(a: str, b: str) -> bool:
    """True if both names stand for the same food: all words of the shorter name appear in
    the longer one, and the extra words do not turn it into another product.

    "tomatoes" ~ "cherry tomato", "chicken" ~ "chicken breast", "oil" ~ "olive oil";
    but "egg" !~ "eggplant", "chicken" !~ "chicken stock", "milk" !~ "coconut milk" or
    "hazelnut milk", "tomato" !~ "tomato paste" (DECIDE-11).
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
        if i < head and _other_product(word):
            return False  # "hazelnut milk", "cream cheese", "garlic bread", "sweet potato"
    return True


def same_name(a: str, b: str) -> bool:
    """True if both names are the same apart from plural forms and word order."""
    return bool(_words(a)) and _words(a) == _words(b)
