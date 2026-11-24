"""Photos for AI recipes, without network (the photo services are faked)."""

import asyncio
import dataclasses

import pytest

from app.services import ai_image
from app.services.ai_recipe import AIError

PIXABAY_HIT = {
    "hits": [
        {
            "pageURL": "https://pixabay.com/photos/fried-rice-123/",
            "user": "anacook",
            "user_id": 42,
            "webformatURL": "https://pixabay.com/get/small.jpg",
            "largeImageURL": "https://pixabay.com/get/large.jpg",
            "tags": "fried rice, rice, food",
        }
    ]
}
PEXELS_HIT = {
    "photos": [
        {
            "url": "https://www.pexels.com/photo/fried-rice-123/",
            "photographer": "Ana Cook",
            "photographer_url": "https://www.pexels.com/@ana",
            "src": {"landscape": "https://images.pexels.com/photos/123/landscape.jpg"},
        }
    ]
}


@pytest.fixture(autouse=True)
def clean_state():
    original = ai_image.settings
    ai_image._cache.clear()
    yield
    ai_image.settings = original
    ai_image._cache.clear()


def use(**changes):
    ai_image.settings = dataclasses.replace(ai_image.settings, **changes)


def fake_get(*answers):
    queue, calls = list(answers), []

    async def fake(url, params, headers=None):
        calls.append((url, params, headers))
        return queue.pop(0)

    return fake, calls


def run(title, ingredients, *answers):
    fake, calls = fake_get(*answers)
    original = ai_image._get
    ai_image._get = fake
    try:
        return asyncio.run(ai_image.picture_for(title, ingredients)), calls
    finally:
        ai_image._get = original


def test_queries_go_from_dish_to_ingredients():
    assert ai_image.queries("Golden Chicken & Spinach Skillet!", ["chicken", "spinach", "rice"]) == [
        "chicken spinach skillet",
        "chicken spinach",
    ]


def test_queries_add_main_ingredients_the_title_leaves_out():
    assert ai_image.queries("Simple Rice Bowl", ["rice", "spinach", "eggs"]) == [
        "rice bowl spinach",
        "rice bowl",
        "rice spinach",
    ]


def hit(url, tags):
    return dict(PIXABAY_HIT["hits"][0], largeImageURL=url, tags=tags)


def test_the_photo_that_shows_the_main_ingredients_wins():
    use(pixabay_api_key="k")
    answer = {"hits": [hit("rice.jpg", "rice, bowl, white rice"),
                       hit("both.jpg", "rice, spinach, bowl, healthy")]}  # fmt: skip
    picture, calls = run("Simple Rice Bowl", ["rice", "spinach"], answer)
    assert picture.url == "both.jpg"
    assert len(calls) == 1  # all main ingredients shown: no further search


def test_a_better_photo_from_a_later_search_is_used():
    use(pixabay_api_key="k")
    only_rice = {"hits": [hit("rice.jpg", "rice, bowl")]}
    both = {"hits": [hit("both.jpg", "spinach, rice")]}
    picture, calls = run("Rice Bowl", ["rice", "spinach"], only_rice, only_rice, both)
    assert picture.url == "both.jpg"
    assert len(calls) == 3


def test_pixabay_photo_with_credit():
    use(pixabay_api_key="k", pexels_api_key="")
    picture, calls = run("Fried Rice", ["rice"], PIXABAY_HIT)
    assert picture.url == "https://pixabay.com/get/large.jpg"
    assert picture.provider == "Pixabay"
    assert picture.photographer == "anacook"
    assert picture.photographer_url == "https://pixabay.com/users/anacook-42/"
    url, params, _ = calls[0]
    assert url == ai_image.PIXABAY_SEARCH
    assert params["category"] == "food" and params["q"] == "fried rice" and params["key"] == "k"


def test_falls_back_to_the_ingredients():
    use(pixabay_api_key="k")
    found = {"hits": [hit("eggs.jpg", "eggs, spinach, breakfast")]}
    picture, calls = run("Zorblax Surprise", ["eggs", "spinach"], {"hits": []}, {"hits": []}, found)
    assert [c[1]["q"] for c in calls] == [
        "zorblax surprise eggs spinach", "zorblax surprise", "eggs spinach"
    ]  # fmt: skip
    assert picture.url == "eggs.jpg"


def test_requests_are_cached_for_a_day():
    use(pixabay_api_key="k")
    run("Fried Rice", [], PIXABAY_HIT)
    picture, calls = run("Fried Rice", [])  # no answer queued: must come from the cache
    assert calls == [] and picture.provider == "Pixabay"


def test_old_pexels_key_still_works():
    use(pixabay_api_key="", pexels_api_key="old")
    picture, calls = run("Fried Rice", [], PEXELS_HIT, PEXELS_HIT)
    assert picture.provider == "Pexels" and picture.photographer == "Ana Cook"
    assert calls[0][2] == {"Authorization": "old"}


def test_no_key_says_how_to_get_photos():
    use(pixabay_api_key="", pexels_api_key="")
    with pytest.raises(AIError) as error:
        asyncio.run(ai_image.picture_for("Fried Rice", []))
    assert "PIXABAY_API_KEY" in ai_image.failure_message(error.value)


def test_nothing_found():
    use(pixabay_api_key="k")
    with pytest.raises(AIError) as error:
        run("Zorblax", ["moon dust"], {"hits": []}, {"hits": []}, {"hits": []})
    assert error.value.reason == "not_found"


def test_photo_already_on_the_page_is_skipped():
    two = {"hits": [dict(PIXABAY_HIT["hits"][0]), dict(PIXABAY_HIT["hits"][0], largeImageURL="https://pixabay.com/get/other.jpg")]}
    use(pixabay_api_key="k")
    fake, _ = fake_get(two)
    original = ai_image._get
    ai_image._get = fake
    try:
        picture = asyncio.run(ai_image.picture_for("Stew", [], ["https://pixabay.com/get/large.jpg"]))
    finally:
        ai_image._get = original
    assert picture.url == "https://pixabay.com/get/other.jpg"
