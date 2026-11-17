"""Settings read from environment variables (see .env.example)."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    # SPOONACULAR_API_KEY locally (.env); API_KEY is the name of the GitHub secret.
    spoonacular_api_key: str = os.getenv("SPOONACULAR_API_KEY") or os.getenv("API_KEY", "")
    request_timeout_s: float = float(os.getenv("REQUEST_TIMEOUT_S", "25"))
    # Local AI (Ollama). In Docker on a Mac use http://host.docker.internal:11434
    ollama_url: str = os.getenv("OLLAMA_URL", "http://localhost:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
    ollama_timeout_s: float = float(os.getenv("OLLAMA_TIMEOUT_S", "180"))
    ollama_keep_alive: str = os.getenv("OLLAMA_KEEP_ALIVE", "30m")  # keep the model loaded
    # Picture for AI recipes: "pexels" (free photo search) or "ollama" (generated, needs 24 GB+).
    image_source: str = os.getenv("IMAGE_SOURCE", "pexels").strip().lower()
    pexels_api_key: str = os.getenv("PEXELS_API_KEY", "")
    ollama_image_model: str = os.getenv("OLLAMA_IMAGE_MODEL", "x/flux2-klein")
    ollama_image_timeout_s: float = float(os.getenv("OLLAMA_IMAGE_TIMEOUT_S", "300"))


settings = Settings()
