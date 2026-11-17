"""Pictures for AI recipes, without a running Ollama (the HTTP call is faked)."""

import asyncio

import pytest

from app.config import settings
from app.services import ai_image
from app.services.ai_recipe import AIError


def run_with(answer=None, error=None):
    sent = []

    async def fake_post(body):
        sent.append(body)
        if error:
            raise AIError(error)
        return answer

    original = ai_image._post
    ai_image._post = fake_post
    try:
        return asyncio.run(ai_image.generate_image("Spinach Omelette", ["eggs", "spinach"])), sent
    finally:
        ai_image._post = original


def test_prompt_names_dish_and_ingredients_without_text():
    prompt = ai_image.build_prompt("Spinach Omelette", ["eggs", "spinach"])
    assert "Spinach Omelette" in prompt
    assert "eggs, spinach" in prompt
    assert "No text" in prompt


def test_picture_comes_back_as_data_url():
    image, sent = run_with({"created": 1, "data": [{"b64_json": "iVBORw0KGgo="}]})
    assert image == "data:image/png;base64,iVBORw0KGgo="
    assert sent[0]["model"] == settings.ollama_image_model
    assert sent[0]["response_format"] == "b64_json"
    assert sent[0]["size"] == ai_image.SIZE


@pytest.mark.parametrize("answer", [{}, {"data": []}, {"data": [{"url": "x"}]}, {"data": [{"b64_json": ""}]}])
def test_unreadable_answer_is_an_error(answer):
    with pytest.raises(AIError) as error:
        run_with(answer)
    assert error.value.reason == "bad_answer"


def test_missing_model_message_names_the_pull_command():
    with pytest.raises(AIError) as error:
        run_with(error="no_model")
    assert "ollama pull" in ai_image.failure_message(error.value)


# --- Pexels and the image source switch ---------------------------------------------

import dataclasses  # noqa: E402

PHOTO = {
    "photos": [
        {
            "url": "https://www.pexels.com/photo/fried-rice-123/",
            "photographer": "Ana Cook",
            "photographer_url": "https://www.pexels.com/@ana",
            "src": {"landscape": "https://images.pexels.com/photos/123/landscape.jpg"},
        }
    ]
}


def with_settings(**changes):
    original = ai_image.settings
    ai_image.settings = dataclasses.replace(original, **changes)
    return original


def pexels_answers(*answers):
    queue, asked = list(answers), []

    async def fake(query):
        asked.append(query)
        return queue.pop(0)

    return fake, asked


def test_queries_go_from_dish_to_ingredients():
    assert ai_image.queries("Golden Chicken & Spinach Skillet!", ["chicken", "spinach", "rice"]) == [
        "Golden Chicken Spinach Skillet",
        "chicken spinach dish",
    ]


def test_pexels_photo_with_credit():
    fake, asked = pexels_answers(PHOTO)
    original_fn, original = ai_image._pexels, with_settings(pexels_api_key="k", image_source="pexels")
    ai_image._pexels = fake
    try:
        picture = asyncio.run(ai_image.picture_for("Fried Rice", ["rice"]))
    finally:
        ai_image._pexels, ai_image.settings = original_fn, original
    assert picture.url.endswith("landscape.jpg")
    assert picture.photographer == "Ana Cook"
    assert picture.page_url.startswith("https://www.pexels.com/photo/")
    assert asked == ["Fried Rice"]


def test_pexels_falls_back_to_the_ingredients():
    fake, asked = pexels_answers({"photos": []}, PHOTO)
    original_fn, original = ai_image._pexels, with_settings(pexels_api_key="k", image_source="pexels")
    ai_image._pexels = fake
    try:
        asyncio.run(ai_image.picture_for("Zorblax Surprise", ["eggs", "spinach"]))
    finally:
        ai_image._pexels, ai_image.settings = original_fn, original
    assert asked == ["Zorblax Surprise", "eggs spinach dish"]


def test_no_key_and_no_ollama_says_how_to_get_photos():
    original = with_settings(pexels_api_key="", image_source="pexels")
    try:
        with pytest.raises(AIError) as error:
            asyncio.run(ai_image.picture_for("Fried Rice", []))
    finally:
        ai_image.settings = original
    assert "PEXELS_API_KEY" in ai_image.failure_message(error.value)


def test_ollama_source_falls_back_to_pexels_when_it_fails():
    async def broken(body):
        raise AIError("no_model")

    fake, asked = pexels_answers(PHOTO)
    saved = (ai_image._post, ai_image._pexels)
    original = with_settings(pexels_api_key="k", image_source="ollama", ollama_image_model="x/flux2-klein")
    ai_image._post, ai_image._pexels = broken, fake
    try:
        picture = asyncio.run(ai_image.picture_for("Fried Rice", []))
    finally:
        (ai_image._post, ai_image._pexels), ai_image.settings = saved, original
    assert picture.photographer == "Ana Cook"


def test_ollama_source_uses_the_generated_picture():
    async def painted(body):
        return {"data": [{"b64_json": "iVBOR"}]}

    saved = ai_image._post
    original = with_settings(image_source="ollama", ollama_image_model="x/flux2-klein")
    ai_image._post = painted
    try:
        picture = asyncio.run(ai_image.picture_for("Fried Rice", []))
    finally:
        ai_image._post, ai_image.settings = saved, original
    assert picture.url == "data:image/png;base64,iVBOR"
    assert picture.photographer is None
