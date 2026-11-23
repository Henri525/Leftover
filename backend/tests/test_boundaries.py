"""Boundary values: just at and just past each limit in the SRD (test plan T-31, T-32, T-43, T-44).

Lecture 6, "Correctness Is Still Your Job": bugs hide at the edges of a rule, so each limit
is tested at the edge (still allowed) and one step past it (no longer allowed).
Every expected result comes from the SRD, not from the code.
The AI is faked, so an accepted request never needs a running Ollama.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import AIRequest
from app.services import ai_recipe
from tests.test_ai_recipe import FRIED_RICE

client = TestClient(app)
ACCEPTED = 200  # HTTP status: the request was taken
REFUSED = 422  # HTTP status: the input was refused as invalid


@pytest.fixture(autouse=True)
def fake_ai(monkeypatch):
    """Answer every AI call with a valid recipe, so only the input rules decide."""

    async def always_a_recipe(messages, schema=None):
        return FRIED_RICE

    monkeypatch.setattr(ai_recipe, "_chat", always_a_recipe)


def send(**fields):
    """Press Generate with eggs, rice and spinach, plus the fields being tested."""
    groceries = [
        {"name": "eggs", "quantity": 6, "unit": "piece"},
        {"name": "rice", "quantity": 500, "unit": "g"},
        {"name": "spinach", "quantity": 300, "unit": "g"},
    ]
    body = {"groceries": groceries, **fields}
    return client.post("/api/generate-ai", json=body).status_code


def send_quantity(quantity):
    """Press Generate with one grocery: eggs, with the quantity being tested."""
    body = {"groceries": [{"name": "eggs", "quantity": quantity, "unit": "piece"}]}
    return client.post("/api/generate-ai", json=body).status_code


# --- T-43: servings from 1 to 6 (FR-43) ---------------------------------------------------


@pytest.mark.parametrize("servings", [1, 6])
def test_t43_servings_at_the_edge_are_accepted(servings):  # FR-43
    assert send(servings=servings) == ACCEPTED


@pytest.mark.parametrize("servings", [0, 7])
def test_t43_servings_just_outside_are_refused(servings):  # FR-43
    assert send(servings=servings) == REFUSED


# --- T-44: no servings chosen means 1 serving (FR-44) ---------------------------------------


def test_t44_no_servings_means_one():  # FR-44
    request = AIRequest(groceries=[{"name": "eggs", "quantity": 6, "unit": "piece"}])
    assert request.servings == 1


# --- T-32: a quantity must be a number greater than 0 (FR-32) -------------------------------


def test_t32_smallest_positive_quantity_is_accepted():  # FR-32
    assert send_quantity(0.01) == ACCEPTED


@pytest.mark.parametrize("quantity", [0, -1, "abc"])
def test_t32_zero_negative_or_text_is_refused(quantity):  # FR-32
    assert send_quantity(quantity) == REFUSED


# --- T-31: generate works with no appliance selected (FR-31) --------------------------------


def test_t31_no_appliances_is_accepted():  # FR-31
    assert send(appliances=[]) == ACCEPTED
