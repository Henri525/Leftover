"""Pydantic schemas for requests and responses (SRD section 2.1)."""

from enum import Enum

from pydantic import BaseModel, Field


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


class Basic(str, Enum):  # FR-2
    oil = "oil"
    salt = "salt"
    sugar = "sugar"
    pepper = "pepper"
    flour = "flour"
    butter = "butter"
    vinegar = "vinegar"
    water = "water"


class Language(str, Enum):  # FR-47/48
    en = "en"
    de = "de"


class Grocery(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    # FR-8/32/42 require quantity and unit. Optional until the frontend has the fields.
    quantity: float | None = Field(default=None, gt=0)
    unit: Unit | None = None
    flagged: bool = False  # FR-7


class GenerateRequest(BaseModel):
    basics: list[Basic] = []  # FR-31: may be empty
    appliances: list[Appliance] = []  # FR-31: may be empty
    groceries: list[Grocery] = Field(min_length=1)  # FR-30
    servings: int = Field(default=1, ge=1, le=6)  # FR-43/44
    language: Language = Language.en  # FR-48


class Ingredient(BaseModel):
    name: str
    amount: float
    unit: str


class Recipe(BaseModel):
    id: int
    title: str
    servings: int
    ingredients: list[Ingredient]  # FR-15
    steps: list[str]  # FR-16
    appliances: list[Appliance]  # FR-17
    flagged_count: int = 0  # FR-21
    image_url: str | None = None  # photo from Spoonacular


class GenerateResponse(BaseModel):
    recipes: list[Recipe]
    message: str | None = None  # FR-19, FR-35, FR-46
