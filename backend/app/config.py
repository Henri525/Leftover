"""Settings read from environment variables (see .env.example)."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    spoonacular_api_key: str = os.getenv("SPOONACULAR_API_KEY", "")
    request_timeout_s: float = float(os.getenv("REQUEST_TIMEOUT_S", "25"))


settings = Settings()
