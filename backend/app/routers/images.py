"""GET /api/image: AI image for one recipe, loaded by the frontend after the recipes are shown."""

from fastapi import APIRouter

router = APIRouter(tags=["images"])


@router.get("/image")
async def image(title: str) -> dict[str, str | None]:
    # TODO: services.ollama_client.generate_image(title)
    # Return the image as a data URL and never store it (NFR-6).
    # On failure return None so the frontend shows the API photo instead.
    return {"image": None}
