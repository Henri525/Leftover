"""What the user reads when there is no recipe or the input is refused (test plan T-35, T-36).

The existing tests compare these messages with the code's own text, so any wording passes,
even a bare "Error.". These tests check what the SRD asks for instead (Lecture 6: the
requirement is the oracle):

- FR-35: when no recipe is left after the checks, the user is told there is no valid recipe
- FR-36: every message that refuses a grocery or refuses to generate states its reason
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import ai_recipe
from tests.test_ai_recipe import answer

client = TestClient(app)


def words(text):
    return text.split()


def says_no_recipe(message):
    """FR-35: the message tells the user that no recipe could be made."""
    text = message.lower()
    return "recipe" in text and any(w in text for w in ("no ", "not ", "could not", "couldn't"))


def gives_a_reason(message):
    """FR-36: a real sentence, not a bare word like "Error." (at least 4 words)."""
    return len(words(message)) >= 4


# --- T-35: no valid recipe left (FR-35) ------------------------------------------------------


def test_t35_no_valid_recipe_is_said_with_a_reason(monkeypatch):  # FR-35, FR-36
    """The AI keeps writing a recipe with chicken, which the user does not have."""

    async def always_chicken(messages, schema=None):
        return answer("Chicken Rice", ("chicken", 200, "g"), ("rice", 200, "g"))

    monkeypatch.setattr(ai_recipe, "_chat", always_chicken)
    body = {
        "groceries": [
            {"name": "eggs", "quantity": 6, "unit": "piece"},
            {"name": "rice", "quantity": 500, "unit": "g"},
        ]
    }
    result = client.post("/api/generate-ai", json=body).json()

    assert result["recipes"] == []
    assert says_no_recipe(result["message"])
    assert gives_a_reason(result["message"])


# --- D-9: a recipe lost over a unit names the unit, not "your settings" (FR-36) ---------------
# Found in the system test of 23 Nov 2026: tomatoes entered as pieces, the AI kept giving
# grams, and the page blamed "all your settings" although none were chosen.


def test_d9_unit_problem_is_named_not_settings(monkeypatch):  # FR-36
    async def tomatoes_in_grams(messages, schema=None):
        return answer("Tomato Stew", ("tomatoes", 400, "g"), ("rice", 200, "g"))

    monkeypatch.setattr(ai_recipe, "_chat", tomatoes_in_grams)
    body = {
        "groceries": [
            {"name": "tomatoes", "quantity": 4, "unit": "piece"},
            {"name": "rice", "quantity": 500, "unit": "g"},
        ]
    }
    result = client.post("/api/generate-ai", json=body).json()

    assert result["recipes"] == []
    assert "settings" not in result["message"].lower()
    assert "tomato" in result["message"].lower()


# --- D-10: the advice after a unit problem fits the unit the user entered (FR-36) -----------
# Found on 28 Nov 2026 while re-testing the D-9 fix: eggs entered in grams, the AI keeps giving
# pieces, and the message tells the user to enter eggs "in g instead", which they already did.


@pytest.mark.xfail(strict=True, reason="D-10 open: fix in ai_recipe.WRONG_UNIT, then remove this")
def test_d10_unit_advice_fits_the_entered_unit(monkeypatch):  # FR-36
    async def eggs_in_pieces(messages, schema=None):
        return answer("Egg Rice", ("eggs", 3, "piece"), ("rice", 200, "g"))

    monkeypatch.setattr(ai_recipe, "_chat", eggs_in_pieces)
    body = {
        "groceries": [
            {"name": "eggs", "quantity": 500, "unit": "g"},
            {"name": "rice", "quantity": 500, "unit": "g"},
        ]
    }
    result = client.post("/api/generate-ai", json=body).json()

    assert result["recipes"] == []
    assert "egg" in result["message"].lower()
    assert "in g instead" not in result["message"]  # the user did enter g


# --- D-12: a missing appliance is named, not "your settings" (FR-36) -------------------------
# Found in the 20-input system test of 28 Nov 2026: without a pan, the AI kept writing pan
# recipes and the user read "fits all your settings", although no option was set.


@pytest.mark.xfail(strict=True, reason="D-12 open: appliance problems end in NO_FITTING_RECIPE")
def test_d12_missing_appliance_is_named_not_settings(monkeypatch):  # FR-36
    async def always_a_pan(messages, schema=None):
        return answer("Egg Fried Rice", ("eggs", 2, "piece"), ("rice", 200, "g"))

    monkeypatch.setattr(ai_recipe, "_chat", always_a_pan)
    body = {
        "groceries": [
            {"name": "eggs", "quantity": 6, "unit": "piece"},
            {"name": "rice", "quantity": 500, "unit": "g"},
        ],
        "appliances": ["stove", "pot"],
    }
    result = client.post("/api/generate-ai", json=body).json()

    assert result["recipes"] == []
    assert "settings" not in result["message"]
    assert "pan" in result["message"]


# --- T-36: every refusal states its reason (FR-36) -------------------------------------------


REFUSALS = {
    "no grocery entered": {"groceries": []},
    "quantity 0": {"groceries": [{"name": "eggs", "quantity": 0, "unit": "piece"}]},
    "quantity is text": {"groceries": [{"name": "eggs", "quantity": "abc", "unit": "piece"}]},
}


@pytest.mark.parametrize("case", REFUSALS)
def test_t36_refusal_states_its_reason(case):  # FR-36
    response = client.post("/api/generate-ai", json=REFUSALS[case])
    assert response.status_code == 422
    message = response.json()["detail"][0]["msg"]
    assert gives_a_reason(message)
