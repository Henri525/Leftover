from app.services.names import names_match


def test_plural_and_extra_words():
    assert names_match("tomatoes", "cherry tomato")
    assert names_match("berries", "mixed berry")
    assert names_match("oil", "olive oil")
    assert names_match("Apples", "apple")


def test_no_false_partial_word_match():
    assert not names_match("egg", "eggplant")
    assert not names_match("pot", "potato")
