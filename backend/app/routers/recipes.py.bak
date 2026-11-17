"""POST /api/generate: returns up to three valid recipes."""

import logging

from fastapi import APIRouter

from app.models import GenerateRequest, GenerateResponse
from app.services import spoonacular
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
