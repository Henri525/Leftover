"""The HTTP layer: our endpoints, with the local AI and the photo search faked."""

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from app.main import app
from app.services import ai_image, ai_recipe
from tests.test_ai_recipe import FRIED_RICE

client = TestClient(app)


@pytest.fixture
def fake_ai(monkeypatch):
    answers = []

    async def fake_chat(messages, schema=None):
        return answers.pop(0)

    monkeypatch.setattr(ai_recipe, "_chat", fake_chat)
    return answers


def test_generate_ai_returns_a_checked_recipe(fake_ai):
    fake_ai.append(FRIED_RICE)
    body = {"groceries": [{"name": g} for g in ("eggs", "rice", "spinach")], "servings": 2}
    answer = client.post("/api/generate-ai", json=body).json()
    assert answer["failed"] is False
    assert answer["recipes"][0]["title"] == "Spinach Egg Fried Rice"
    assert answer["recipes"][0]["ai"] is True


def test_ai_ideas_returns_three_dishes(fake_ai):
    fake_ai.append(
        {
            "ideas": [
                {"title": "Spinach Egg Fried Rice", "kind": "pan dish"},
                {"title": "Spinach Rice Soup", "kind": "soup"},
                {"title": "Baked Spinach Rice Cakes", "kind": "bake"},
            ]
        }
    )
    body = {"groceries": [{"name": g} for g in ("eggs", "rice", "spinach")]}
    assert len(client.post("/api/ai-ideas", json=body).json()["ideas"]) == 3


def test_ollama_not_running_is_reported(monkeypatch):
    async def down(messages, schema=None):
        raise ai_recipe.AIError("unavailable")

    monkeypatch.setattr(ai_recipe, "_chat", down)
    answer = client.post("/api/generate-ai", json={"groceries": [{"name": "eggs"}]}).json()
    assert answer["failed"] is True
    assert "Ollama" in answer["message"]


def test_request_without_groceries_is_refused():  # FR-30
    assert client.post("/api/generate-ai", json={"groceries": []}).status_code == 422


def test_describe_needs_a_few_words():
    body = {"mode": "describe", "brief": "food"}
    assert client.post("/api/generate-ai", json=body).status_code == 422


def test_missing_photo_key_gives_a_message(monkeypatch):
    async def no_key(title, ingredients, avoid=None):
        raise ai_recipe.AIError("disabled")

    monkeypatch.setattr(ai_image, "picture_for", no_key)
    answer = client.post("/api/recipe-image", json={"title": "Fried Rice"}).json()
    assert answer["image_url"] is None
    assert "PIXABAY_API_KEY" in answer["message"]


def test_frontend_is_served():
    assert "Leftover" in client.get("/").text
