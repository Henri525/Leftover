from app.services.names import names_match, same_name, step_mentions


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


def test_step_mentions():
    assert step_mentions("tomato", "cherry tomatoes")
    assert step_mentions("egg whites", "egg")
    assert step_mentions("lemon juice", "lemons")
    assert not step_mentions("chocolate egg", "egg")
    assert not step_mentions("cake mix", "milk")
