"""Settings read from environment variables (see .env.example).

A `.env` file in the project root is optional. If it exists, its settings are loaded here,
so `uvicorn app.main:app` works with and without it. Variables already set in the
environment win, so Docker Compose's OLLAMA_URL keeps its precedence.
"""

import os
from dataclasses import dataclass
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


def load_env_file(path: Path) -> None:
    """Set KEY=VALUE lines of `path` that are not set yet. A missing file is fine."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (FileNotFoundError, IsADirectoryError, PermissionError):
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.removeprefix("export ").split("=", 1)
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()  # inline comment
        if key and key not in os.environ:
            os.environ[key] = value


load_env_file(ENV_FILE)


@dataclass(frozen=True)
class Settings:
    request_timeout_s: float = float(os.getenv("REQUEST_TIMEOUT_S", "25"))  # photo search
    # Local AI (Ollama). In Docker on a Mac use http://host.docker.internal:11434
    ollama_url: str = os.getenv("OLLAMA_URL", "http://localhost:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
    # Longest wait for one answer of the model (SDD AD-4). A retry starts only within 30 s.
    # Limits against too many requests (see app/services/limits.py).
    ai_requests_per_minute: int = int(os.getenv("AI_REQUESTS_PER_MINUTE", "30"))
    ai_max_busy: int = int(os.getenv("AI_MAX_BUSY", "6"))
    photo_requests_per_minute: int = int(os.getenv("PHOTO_REQUESTS_PER_MINUTE", "60"))
    ollama_timeout_s: float = float(os.getenv("OLLAMA_TIMEOUT_S", "60"))
    # The chef prompt plus rules is long; a small context would cut it off.
    ollama_num_ctx: int = int(os.getenv("OLLAMA_NUM_CTX", "8192"))
    ollama_keep_alive: str = os.getenv("OLLAMA_KEEP_ALIVE", "30m")  # keep the model loaded
    # Photo for AI recipes: "pixabay" (free key) or "pexels" (only keys from before autumn 2026).
    image_source: str = os.getenv("IMAGE_SOURCE", "pixabay").strip().lower()
    pixabay_api_key: str = os.getenv("PIXABAY_API_KEY", "")
    pexels_api_key: str = os.getenv("PEXELS_API_KEY", "")


settings = Settings()
