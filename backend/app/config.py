"""Settings read from environment variables (see .env.example)."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    request_timeout_s: float = float(os.getenv("REQUEST_TIMEOUT_S", "25"))  # photo search
    # Local AI (Ollama). In Docker on a Mac use http://host.docker.internal:11434
    ollama_url: str = os.getenv("OLLAMA_URL", "http://localhost:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
    # Longest wait for one answer of the model (SDD AD-4). A retry starts only within 30 s.
    ollama_timeout_s: float = float(os.getenv("OLLAMA_TIMEOUT_S", "60"))
    # The chef prompt plus rules is long; a small context would cut it off.
    ollama_num_ctx: int = int(os.getenv("OLLAMA_NUM_CTX", "8192"))
    ollama_keep_alive: str = os.getenv("OLLAMA_KEEP_ALIVE", "30m")  # keep the model loaded
    # Photo for AI recipes: "pixabay" (free key) or "pexels" (only keys from before autumn 2026).
    image_source: str = os.getenv("IMAGE_SOURCE", "pixabay").strip().lower()
    pixabay_api_key: str = os.getenv("PIXABAY_API_KEY", "")
    pexels_api_key: str = os.getenv("PEXELS_API_KEY", "")


settings = Settings()
