"""Settings read from environment variables (see .env.example)."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    spoonacular_api_key: str = os.getenv("SPOONACULAR_API_KEY", "")
    ollama_host: str = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    ollama_text_model: str = os.getenv("OLLAMA_TEXT_MODEL", "qwen3:8b")
    ollama_image_model: str = os.getenv("OLLAMA_IMAGE_MODEL", "x/flux2-klein:4b")
    request_timeout_s: float = float(os.getenv("REQUEST_TIMEOUT_S", "25"))


settings = Settings()
