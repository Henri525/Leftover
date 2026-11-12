"""FastAPI entry point: serves the API under /api and the static frontend under /."""

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.routers import recipes

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"

# Show in the terminal what each search found and why recipes were dropped.
logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)

app = FastAPI(title="Leftover")

app.include_router(recipes.router, prefix="/api")


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


# Must be mounted last, otherwise it would shadow the /api routes.
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
