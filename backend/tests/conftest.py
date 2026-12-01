"""Shared test setup."""

import pytest

from app.services.limits import ai_limiter, photo_limiter


@pytest.fixture(autouse=True)
def fresh_limits():
    """Every test starts with empty request limits, so many API tests in a row are fine."""
    ai_limiter.reset()
    photo_limiter.reset()
    yield
    ai_limiter.reset()
    photo_limiter.reset()
