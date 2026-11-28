"""What the user sees when the local AI fails (test plan T-34, T-49, T-N4).

The AI is never really broken here. The connection to Ollama is replaced by a fake
that fails on purpose (Lecture 6, MedChat decision AD-10: a fake model below system level).
Every expected result comes from the SRD, not from the code:

- FR-34: a short notice when the Language Model is not available
- FR-49: the same notice when the answer cannot be read as recipes
- NFR-4: the notice has at most 20 words, and 0 recipes are shown, in 10 of 10 tries
"""

import asyncio

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.models import AIRequest
from app.services import ai_recipe

client = TestClient(app)
EGGS_AND_RICE = {
    "groceries": [
        {"name": "eggs", "quantity": 6, "unit": "piece"},
        {"name": "rice", "quantity": 500, "unit": "g"},
    ]
}


# --- the fake Ollama ------------------------------------------------------------------


def fake_ollama(monkeypatch, handler):
    """Every request the app sends to Ollama is answered by `handler` instead."""
    real_client = httpx.AsyncClient

    def client_with_fake(**kwargs):
        return real_client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(ai_recipe.httpx, "AsyncClient", client_with_fake)


def not_running(request):
    """Pretend Ollama is not running (the Ollama app was never started)."""
    raise httpx.ConnectError("connection refused", request=request)


def too_slow(request):
    """Pretend Ollama takes too long to answer (computer too slow or Ollama hangs)."""
    raise httpx.ReadTimeout("no answer in time", request=request)


def model_not_pulled(request):
    """Pretend the AI model is missing (error 404: `ollama pull qwen2.5:7b` was never run)."""
    return httpx.Response(404, json={"error": "model not found"})


def server_error(request):
    """Pretend Ollama crashed while answering (error 500)."""
    return httpx.Response(500, text="internal error")


def broken_json(request):
    """Pretend the AI answers with garbled text that cannot be read."""
    return httpx.Response(200, json={"message": {"content": "{ this is not json"}})


def json_but_not_a_recipe(request):
    """Pretend the AI answers in the right format, but with no recipe in it."""
    return httpx.Response(200, json={"message": {"content": "[1, 2, 3]"}})


def answer_without_message(request):
    """Pretend the AI sends an empty answer with nothing useful in it."""
    return httpx.Response(200, json={"done": True})


FAILURES = {
    "not running": not_running,
    "timeout": too_slow,
    "model not pulled": model_not_pulled,
    "server error": server_error,
}
UNREADABLE = {
    "broken JSON": broken_json,
    "JSON that is not a recipe": json_but_not_a_recipe,
    "answer without a message": answer_without_message,
}


def generate():
    return asyncio.run(ai_recipe.generate(AIRequest(**EGGS_AND_RICE)))


def is_short_notice(response):
    """The SRD's 'short notice': a message instead of recipes, at most 20 words (NFR-4)."""
    return (
        response.failed is True
        and response.recipes == []
        and bool(response.message)
        and len(response.message.split()) <= 20
    )


# --- T-34: model not available (FR-34) ---------------------------------------------------


@pytest.mark.parametrize("cause", FAILURES)
def test_t34_model_not_available_gives_short_notice(monkeypatch, cause):  # FR-34, NFR-4
    fake_ollama(monkeypatch, FAILURES[cause])
    assert is_short_notice(generate())


def test_t34_notice_reaches_the_page(monkeypatch):  # FR-34, integration through the API
    fake_ollama(monkeypatch, not_running)
    answer = client.post("/api/generate-ai", json=EGGS_AND_RICE).json()
    assert answer["failed"] is True
    assert answer["recipes"] == []
    assert answer["message"]


def test_t34_dish_ideas_also_give_a_notice(monkeypatch):  # FR-34, /api/ai-ideas
    fake_ollama(monkeypatch, not_running)
    answer = client.post("/api/ai-ideas", json=EGGS_AND_RICE).json()
    assert answer["ideas"] == []
    assert answer["message"]


def test_t34_missing_model_is_told_apart_from_ollama_off(monkeypatch):  # FR-34, closes M-15
    """Ollama off and model not downloaded need different fixes (start the app vs download the
    model), so the two notices must differ, and the second names the model (DECIDE-12 keeps
    these setup hints)."""
    with monkeypatch.context() as patch:
        fake_ollama(patch, not_running)
        ollama_off = generate().message
    with monkeypatch.context() as patch:
        fake_ollama(patch, model_not_pulled)
        model_missing = generate().message
    assert model_missing != ollama_off
    assert settings.ollama_model in model_missing


# --- T-49: answer cannot be read as recipes (FR-49) ----------------------------------------


@pytest.mark.parametrize("cause", UNREADABLE)
def test_t49_unreadable_answer_gives_short_notice(monkeypatch, cause):  # FR-49, NFR-4
    fake_ollama(monkeypatch, UNREADABLE[cause])
    assert is_short_notice(generate())


# --- T-N4: availability, 10 of 10 tries (NFR-4) ---------------------------------------------


def test_tn4_notice_in_10_of_10_tries(monkeypatch):  # NFR-4
    fake_ollama(monkeypatch, not_running)
    results = [generate() for _ in range(10)]
    assert sum(is_short_notice(r) for r in results) == 10


# --- warm-up must never crash the page ------------------------------------------------------


def test_warm_up_with_ollama_off_does_not_crash(monkeypatch):
    fake_ollama(monkeypatch, not_running)
    assert client.post("/api/ai-warmup").status_code == 204
