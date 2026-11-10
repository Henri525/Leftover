"""Settings read from environment variables (see .env.example)."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    # SPOONACULAR_API_KEY locally (.env); API_KEY is the name of the GitHub secret.
    spoonacular_api_key: str = os.getenv("SPOONACULAR_API_KEY") or os.getenv("API_KEY", "")
    request_timeout_s: float = float(os.getenv("REQUEST_TIMEOUT_S", "25"))


settings = Settings()
