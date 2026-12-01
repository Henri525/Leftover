"""The HTTP layer: our endpoints, with the local AI and the photo search faked."""

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from app.main import app
from app.services import ai_image, ai_recipe
from tests.test_ai_recipe import FRIED_RICE

client = TestClient(app)
GROCERIES = [
    {"name": "eggs", "quantity": 6, "unit": "piece"},
    {"name": "rice", "quantity": 500, "unit": "g"},
    {"name": "spinach", "quantity": 200, "unit": "g"},
]


@pytest.fixture
def fake_ai(monkeypatch):
    answers = []

    async def fake_chat(messages, schema=None):
        return answers.pop(0)

    monkeypatch.setattr(ai_recipe, "_chat", fake_chat)
    return answers


def test_generate_ai_returns_a_checked_recipe(fake_ai):
    fake_ai.append(FRIED_RICE)
    body = {"groceries": GROCERIES, "servings": 2}
    answer = client.post("/api/generate-ai", json=body).json()
    assert answer["failed"] is False
    assert answer["recipes"][0]["title"] == "Spinach Egg Fried Rice"
    assert answer["recipes"][0]["ai"] is True


def test_ai_ideas_returns_three_dishes(fake_ai):
    fake_ai.append(
        {
            "ideas": [
                {"title": "Spinach Egg Fried Rice", "kind": "pan dish", "ingredients": ["eggs"]},
                {"title": "Spinach Rice Soup", "kind": "soup", "ingredients": ["rice"]},
                {"title": "Baked Spinach Rice Cakes", "kind": "bake", "ingredients": ["rice"]},
            ]
        }
    )
    assert len(client.post("/api/ai-ideas", json={"groceries": GROCERIES}).json()["ideas"]) == 3


def test_ai_ideas_says_what_is_missing_when_nothing_fits(fake_ai):  # D-6
    fajitas = {"ideas": [{"title": "Fajitas", "kind": "pan dish", "ingredients": ["tortillas"]}]}
    fake_ai.extend([fajitas, fajitas])
    answer = client.post("/api/ai-ideas", json={"groceries": GROCERIES}).json()
    assert answer["ideas"] == []
    assert answer["also_need"] == ["tortillas"]


def test_ollama_not_running_is_reported(monkeypatch):
    async def down(messages, schema=None):
        raise ai_recipe.AIError("unavailable")

    monkeypatch.setattr(ai_recipe, "_chat", down)
    answer = client.post("/api/generate-ai", json={"groceries": GROCERIES}).json()
    assert answer["failed"] is True
    assert "Ollama" in answer["message"]


def test_request_without_groceries_is_refused():  # FR-30
    assert client.post("/api/generate-ai", json={"groceries": []}).status_code == 422


def test_grocery_without_quantity_is_refused():  # FR-8
    body = {"groceries": [{"name": "eggs", "unit": "piece"}]}
    assert client.post("/api/generate-ai", json=body).status_code == 422


def test_more_than_six_servings_is_refused():  # FR-43
    body = {"groceries": GROCERIES, "servings": 7}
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


def test_a_flood_of_ai_requests_gets_429(fake_ai, monkeypatch):  # security: request limits
    from app.services.limits import ai_limiter

    monkeypatch.setattr(ai_limiter, "per_minute", 2)
    fake_ai.extend([FRIED_RICE, FRIED_RICE])
    body = {"groceries": GROCERIES}
    assert client.post("/api/generate-ai", json=body).status_code == 200
    assert client.post("/api/generate-ai", json=body).status_code == 200
    refused = client.post("/api/generate-ai", json=body)
    assert refused.status_code == 429
    assert "Too many requests" in refused.json()["detail"]
