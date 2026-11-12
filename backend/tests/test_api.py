"""The HTTP layer: our endpoint on one side, Spoonacular (faked with respx) on the other."""

import pytest

pytest.importorskip("fastapi")
respx = pytest.importorskip("respx")

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import app
from app.services import spoonacular
from tests import fake_spoonacular as fake

client = TestClient(app)
SEARCH = f"{spoonacular.BASE_URL}/recipes/findByIngredients"
BULK = f"{spoonacular.BASE_URL}/recipes/informationBulk"


@pytest.fixture(autouse=True)
def api_key(monkeypatch):
    monkeypatch.setattr(spoonacular, "settings", Settings(spoonacular_api_key="test-key"))


def fake_search(request: httpx.Request) -> httpx.Response:
    groceries = request.url.params["ingredients"].split(",")
    return httpx.Response(200, json=fake.find_by_ingredients(groceries))


def fake_bulk(request: httpx.Request) -> httpx.Response:
    ids = [int(i) for i in request.url.params["ids"].split(",")]
    return httpx.Response(200, json=fake.information_bulk(ids))


def post(*groceries):
    return client.post("/api/generate", json={"groceries": [{"name": g} for g in groceries]})


@respx.mock
def test_generate_returns_at_most_three_checked_recipes():
    search = respx.get(SEARCH).mock(side_effect=fake_search)
    respx.get(BULK).mock(side_effect=fake_bulk)

    response = post("eggs", "spinach", "rice", "tomatoes", "cheese")

    assert response.status_code == 200
    recipes = response.json()["recipes"]
    assert len(recipes) == 3
    assert all(r["steps"] and r["ingredients"] for r in recipes)

    sent = search.calls.last.request
    assert sent.headers["x-api-key"] == "test-key"
    assert "test-key" not in str(sent.url)
    assert sent.url.params["ignorePantry"] == "true"
    assert sent.url.params["number"] == "100"


@respx.mock
def test_no_detail_request_when_nothing_fits():
    respx.get(SEARCH).mock(side_effect=fake_search)
    bulk = respx.get(BULK).mock(side_effect=fake_bulk)

    response = post("rice")

    assert response.json()["recipes"] == []
    assert not bulk.called


@pytest.mark.parametrize(
    ("status", "words"),
    [(402, "limit is used up"), (401, "rejected"), (500, "did not answer")],
)
@respx.mock
def test_notice_when_spoonacular_fails(status, words):  # FR-34, NFR-4
    respx.get(SEARCH).mock(return_value=httpx.Response(status))

    answer = post("eggs").json()

    assert answer["recipes"] == []
    assert answer["failed"] is True
    assert words in answer["message"]


@respx.mock
def test_notice_when_spoonacular_cannot_be_reached():
    respx.get(SEARCH).mock(side_effect=httpx.ConnectError("no route"))

    answer = post("eggs").json()

    assert answer["failed"] is True
    assert "did not answer" in answer["message"]


def test_notice_when_the_key_is_missing(monkeypatch):
    monkeypatch.setattr(spoonacular, "settings", Settings(spoonacular_api_key=""))

    answer = post("eggs").json()

    assert answer["failed"] is True
    assert "no Spoonacular API key" in answer["message"]


@respx.mock
def test_no_match_is_not_a_failure():
    respx.get(SEARCH).mock(side_effect=fake_search)
    assert post("rice").json()["failed"] is False


def test_request_without_groceries_is_refused():  # FR-30
    assert client.post("/api/generate", json={"groceries": []}).status_code == 422


def test_frontend_is_served():
    assert "Leftover" in client.get("/").text
