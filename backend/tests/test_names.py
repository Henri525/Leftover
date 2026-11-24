from app.services.names import names_match, same_name


def test_plural_and_extra_words():
    assert names_match("tomatoes", "cherry tomato")
    assert names_match("berries", "mixed berry")
    assert names_match("Apples", "apple")
    assert names_match("chicken", "chicken breast")


def test_no_false_partial_word_match():
    assert not names_match("egg", "eggplant")
    assert not names_match("pot", "potato")


def test_same_name_ignores_plural_only():
    assert same_name("Eggs", "egg")
    assert same_name("cherry tomatoes", "cherry tomato")
    assert not same_name("tomato", "tomato paste")
    assert not same_name("", "")


def test_compound_products_are_other_foods():  # DECIDE-11, V-5
    assert not names_match("chicken", "chicken stock")
    assert not names_match("tomatoes", "tomato paste")
    assert not names_match("milk", "coconut milk")
    assert not names_match("cheese", "cream cheese")
    assert not names_match("eggs", "egg noodles")
    assert not names_match("chicken stock", "chicken")


def test_cuts_and_kinds_are_the_same_food():
    assert names_match("eggs", "egg yolks")
    assert names_match("spinach", "baby spinach leaves")
    assert names_match("rice", "cooked basmati rice")
    assert names_match("cheese", "grated cheddar cheese")
