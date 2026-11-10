"""Calls to Ollama: text model (names, translation, conversions) and image model."""


async def normalize_names(names: list[str]) -> dict[str, str | None]:
    """Map typed names (DE/EN, typos, synonyms) to English names; None if unknown. FR-23/24/46."""
    raise NotImplementedError


async def translate_recipe(recipe: dict, language: str) -> dict:
    """Translate title, ingredients and steps. FR-47."""
    raise NotImplementedError


async def grams_per_piece(ingredient: str) -> float:
    """Estimate weight of one piece, e.g. one egg. FR-45."""
    raise NotImplementedError


async def generate_image(title: str) -> str:
    """POST {OLLAMA_HOST}/v1/images/generations and return a data URL."""
    raise NotImplementedError
