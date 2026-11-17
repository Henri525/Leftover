"""Pydantic schemas for requests and responses (SRD section 2.1)."""

from enum import Enum

from pydantic import BaseModel, Field, model_validator


class Unit(str, Enum):  # FR-22
    g = "g"
    kg = "kg"
    ml = "ml"
    l = "l"
    piece = "piece"


class Appliance(str, Enum):  # FR-3
    stove = "stove"
    oven = "oven"
    microwave = "microwave"
    pan = "pan"
    pot = "pot"
    blender = "blender"


class Grocery(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    # FR-8/32/42 require quantity and unit. Optional until the frontend has the fields.
    quantity: float | None = Field(default=None, gt=0)
    unit: Unit | None = None
    flagged: bool = False  # FR-7


class Ingredient(BaseModel):
    name: str
    amount: float
    unit: str
    pantry: bool = False  # assumed basic, not from the user's list
    component: str | None = None  # AI recipes: "Sauce", "To serve" ... for grouping


class Nutrition(BaseModel):
    """Per serving. Estimates by the AI, not measured."""

    calories: int
    protein: int  # g
    fat: int  # g
    carbs: int  # g


class Step(BaseModel):
    title: str
    text: str
    minutes: int | None = None


class Recipe(BaseModel):
    id: int
    title: str
    servings: int
    ingredients: list[Ingredient]  # FR-15
    steps: list[str]  # FR-16
    appliances: list[Appliance]  # FR-17
    uses: list[str] = []  # the user's groceries this recipe uses
    uses_flagged: list[str] = []  # ... and which of them are flagged "use first"
    flagged_count: int = 0  # FR-21
    ready_in_minutes: int | None = None
    image_url: str | None = None  # photo, loaded by the page afterwards (/api/recipe-image)
    source_url: str | None = None  # original recipe
    # Only for recipes written by the local AI:
    ai: bool = False
    description: str | None = None  # the flavour idea in one sentence
    prep_minutes: int | None = None
    cook_minutes: int | None = None
    chef_note: str | None = None
    difficulty: str | None = None
    cuisine: str | None = None
    diet_tags: list[str] = []
    nutrition: Nutrition | None = None
    step_details: list[Step] = []  # same steps as `steps`, with title and duration
    tips: list[str] = []
    storage: str | None = None


class GenerateResponse(BaseModel):
    recipes: list[Recipe]
    message: str | None = None  # FR-19, FR-34, FR-35
    failed: bool = False  # True: recipes could not be loaded (FR-34), not "nothing fits"
    also_need: list[str] = []  # groceries that recipes just outside the list also need


class ImageRequest(BaseModel):
    """A photo for a recipe the local AI wrote."""

    title: str = Field(min_length=1, max_length=120)
    ingredients: list[str] = Field(default=[], max_length=20)
    avoid: list[str] = Field(default=[], max_length=10)  # photo URLs already on the page


class ImageResponse(BaseModel):
    image_url: str | None = None  # photo URL, only to show it now (no permanent hotlinking)
    provider: str | None = None  # "Pixabay" or "Pexels", for the credit
    photographer: str | None = None
    photographer_url: str | None = None
    page_url: str | None = None  # the photo on the provider's site
    message: str | None = None  # why there is no picture


class Mode(str, Enum):
    ingredients = "ingredients"  # cook from the user's list
    describe = "describe"  # free text, e.g. "finger food for a birthday party"


class RecipeStyle(str, Enum):
    easy = "easy"  # easy weeknight: one pan or pot, few steps
    gourmet = "gourmet"  # more ambitious, still doable at home


class Diet(str, Enum):
    vegan = "vegan"
    vegetarian = "vegetarian"
    gluten_free = "gluten-free"
    keto = "keto"
    low_carb = "low-carb"
    dairy_free = "dairy-free"


class AIRequest(BaseModel):
    """POST /api/generate-ai: one recipe written by the local AI."""

    mode: Mode = Mode.ingredients
    groceries: list[Grocery] = Field(default=[], max_length=30)
    brief: str = Field(default="", max_length=500)
    servings: int = Field(default=2, ge=1, le=20)
    style: RecipeStyle = RecipeStyle.easy
    diets: list[Diet] = []
    quick: bool = False  # at most 30 minutes
    max_calories: int | None = Field(default=None, ge=100, le=3000)  # per serving
    exclude: list[str] = Field(default=[], max_length=10)  # titles of earlier answers
    slot: int | None = Field(default=None, ge=0, le=2)  # which of the 3 parallel ideas
    dish: str | None = Field(default=None, max_length=120)  # write exactly this dish (from /ideas)
    appliances: list[Appliance] | None = None

    @model_validator(mode="after")
    def needs_input(self):
        if self.mode == Mode.ingredients and not self.groceries:
            raise ValueError("Add at least one ingredient.")
        if self.mode == Mode.describe and len(self.brief.strip()) < 8:
            raise ValueError("Describe in a few words what you would like to cook.")
        return self


class IdeasResponse(BaseModel):
    """POST /api/ai-ideas: three clearly different dishes, planned in one go."""

    ideas: list[str] = []  # empty: the page falls back to three independent requests
    message: str | None = None
