"""The recipe API. All recipes are written by the local AI (Ollama).

POST /api/ai-ideas: three clearly different dishes for the request.
POST /api/generate-ai: one recipe (for one of those dishes).
POST /api/recipe-image: a photo for that recipe (Pixabay).
POST /api/ai-warmup: loads the model while the user is still typing."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request

from app.models import (
    AIRequest,
    GenerateResponse,
    IdeasResponse,
    ImageRequest,
    ImageResponse,
)
from app.services import ai_image, ai_recipe
from app.services.limits import Limiter, ai_limiter, photo_limiter

log = logging.getLogger(__name__)


def _slot(limiter: Limiter):
    """A FastAPI dependency: refuses the request with 429, or holds a slot while it runs."""

    async def slot(request: Request):
        address = request.client.host if request.client else "unknown"
        reason = limiter.enter(address)
        if reason:
            log.warning("Refused a request from %s: %s", address, reason)
            raise HTTPException(status_code=429, detail=reason)
        try:
            yield
        finally:
            limiter.leave()

    return slot


ai_slot = Depends(_slot(ai_limiter))
photo_slot = Depends(_slot(photo_limiter))
router = APIRouter(tags=["recipes"])


@router.post("/ai-ideas", response_model=IdeasResponse, dependencies=[ai_slot])
async def ai_ideas(request: AIRequest) -> IdeasResponse:
    """Step 1 for the local AI: three clearly different dishes, planned in one call."""
    try:
        plan = await ai_recipe.plan_ideas(request)
    except ai_recipe.AIError as error:
        log.warning("AI ideas failed (%s)", error.reason)
        message = ai_recipe.FAILURES[error.reason].format(model=ai_recipe.settings.ollama_model)
        return IdeasResponse(message=message)
    if not plan.ideas and plan.extras:  # every dish the AI had in mind needs something else
        return IdeasResponse(message=ai_recipe.NO_AI_RECIPE, also_need=plan.extras[:3])
    return IdeasResponse(ideas=plan.ideas)


@router.post("/generate-ai", response_model=GenerateResponse, dependencies=[ai_slot])
async def generate_ai(request: AIRequest) -> GenerateResponse:
    response = await ai_recipe.generate(request)
    log.info("AI answer: %d recipe(s). %s", len(response.recipes), response.message or "")
    return response


@router.post("/recipe-image", response_model=ImageResponse, dependencies=[photo_slot])
async def recipe_image(request: ImageRequest) -> ImageResponse:
    try:
        picture = await ai_image.picture_for(request.title, request.ingredients, request.avoid)
    except ai_recipe.AIError as error:
        log.warning("No picture for '%s' (%s)", request.title, error.reason)
        return ImageResponse(message=ai_image.failure_message(error))
    log.info("Picture ready for '%s'", request.title)
    return ImageResponse(
        image_url=picture.url,
        provider=picture.provider,
        photographer=picture.photographer,
        photographer_url=picture.photographer_url,
        page_url=picture.page_url,
    )


@router.post("/ai-warmup", status_code=204, dependencies=[photo_slot])
async def ai_warmup() -> None:
    """Loads the AI model into memory while the user is still typing (shorter first wait)."""
    await ai_recipe.warm_up()
