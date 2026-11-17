"""POST /api/generate: up to three valid Spoonacular recipes.
POST /api/generate-ai: one recipe written by the local AI (Ollama).
POST /api/recipe-image: a picture for that recipe (Ollama image model)."""

import logging

from fastapi import APIRouter

from app.models import AIRequest, GenerateRequest, GenerateResponse, ImageRequest, ImageResponse
from app.services import ai_image, ai_recipe, spoonacular
from app.services.recipe_service import build_response, failure_response

router = APIRouter(tags=["recipes"])
log = logging.getLogger(__name__)


@router.post("/generate", response_model=GenerateResponse)
async def generate(request: GenerateRequest) -> GenerateResponse:
    # Open: typo/synonym/German names FR-23/24/46, German recipes FR-47
    try:
        search = await spoonacular.find_candidates([g.name for g in request.groceries])
    except spoonacular.SpoonacularError as error:
        log.warning("Spoonacular request failed (%s): %s", error.reason, error)
        return failure_response(error.reason)

    response = build_response(search.candidates, request, search.blockers)
    log.info("Answer: %d recipe(s). %s", len(response.recipes), response.message or "")
    return response


@router.post("/generate-ai", response_model=GenerateResponse)
async def generate_ai(request: AIRequest) -> GenerateResponse:
    response = await ai_recipe.generate(request)
    log.info("AI answer: %d recipe(s). %s", len(response.recipes), response.message or "")
    return response


@router.post("/recipe-image", response_model=ImageResponse)
async def recipe_image(request: ImageRequest) -> ImageResponse:
    try:
        picture = await ai_image.picture_for(request.title, request.ingredients)
    except ai_recipe.AIError as error:
        log.warning("No picture for '%s' (%s)", request.title, error.reason)
        return ImageResponse(message=ai_image.failure_message(error))
    log.info("Picture ready for '%s'", request.title)
    return ImageResponse(
        image_url=picture.url,
        photographer=picture.photographer,
        photographer_url=picture.photographer_url,
        page_url=picture.page_url,
    )


@router.post("/ai-warmup", status_code=204)
async def ai_warmup() -> None:
    """Loads the AI model into memory while the user is still typing (shorter first wait)."""
    await ai_recipe.warm_up()
