"""POST /api/generate: returns up to three valid recipes."""

from fastapi import APIRouter

from app.models import GenerateRequest, GenerateResponse

router = APIRouter(tags=["recipes"])


@router.post("/generate", response_model=GenerateResponse)
async def generate(request: GenerateRequest) -> GenerateResponse:
    # TODO:
    # 1. services.ollama_client.normalize_names()   FR-23/24/46
    # 2. services.spoonacular.find_candidates()      recipe API
    # 3. services.filters.select_recipes()           FR-11/12/13/20/21/26/28/29
    # 4. services.ollama_client.translate() if DE    FR-47
    # On API outage or unreadable answer: short notice   FR-34/49, NFR-4
    return GenerateResponse(recipes=[], message="Not implemented yet.")
