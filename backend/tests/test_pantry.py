import pytest

from app.models import Basic
from app.services.pantry import is_pantry


@pytest.mark.parametrize(
    "name",
    [
        "salt", "kosher salt", "sea salt", "salt and pepper", "freshly ground black pepper",
        "sugar", "granulated sugar", "light brown sugar", "olive oil", "extra virgin olive oil",
        "vegetable oil", "all purpose flour", "unsalted butter", "white wine vinegar",
        "balsamic vinegar", "water", "cold water", "paprika", "ground cumin", "dried oregano",
        "red pepper flakes", "bay leaves", "ground ginger", "baking powder", "baking soda",
        "vanilla extract",
    ],
)  # fmt: skip
def test_basics_are_pantry(name):
    assert is_pantry(name)


@pytest.mark.parametrize(
    "name",
    [
        "bell pepper", "red bell peppers", "peanut butter", "white wine", "white rice",
        "tomato", "egg", "soy sauce", "fresh basil", "fresh ginger", "ginger", "garlic",
        "onion", "milk", "cream", "ice cream", "sea bass", "hot sauce", "sesame oil", "",
    ],
)  # fmt: skip
def test_real_groceries_are_not_pantry(name):
    assert not is_pantry(name)


def test_only_selected_basics_count():  # FR-2, FR-11
    assert is_pantry("olive oil", {Basic.oil})
    assert not is_pantry("olive oil", {Basic.salt})
    assert is_pantry("smoked paprika", {Basic.spices})
    assert not is_pantry("smoked paprika", {Basic.salt, Basic.pepper})
    assert is_pantry("salt and pepper", {Basic.salt, Basic.pepper})
    assert not is_pantry("salt and pepper", {Basic.salt})
    assert not is_pantry("salt", set())
