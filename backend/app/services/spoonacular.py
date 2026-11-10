"""Client for the Spoonacular recipe API.

Planned calls:
- GET /recipes/findByIngredients?ingredients=...&ranking=2&ignorePantry=true
- GET /recipes/informationBulk?ids=...  (ingredients, servings, steps, equipment, image)
"""

BASE_URL = "https://api.spoonacular.com"

# Spoonacular equipment names -> our six appliances (FR-3, FR-12)
EQUIPMENT_MAP: dict[str, str] = {
    "stove": "stove",
    "oven": "oven",
    "microwave": "microwave",
    "frying pan": "pan",
    "pan": "pan",
    "pot": "pot",
    "sauce pan": "pot",
    "blender": "blender",
}


async def find_candidates(ingredients: list[str]) -> list[dict]:
    raise NotImplementedError
