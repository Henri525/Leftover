"""Deterministic recipe checks. No API or LLM calls in here, so it is easy to test (NFR-1/2)."""


def select_recipes(candidates: list[dict], request: object) -> list[dict]:
    """Drop invalid recipes, sort by flagged groceries, return at most three.

    FR-11 missing ingredient, FR-12 missing appliance, FR-13 no flagged grocery,
    FR-20/26 too much of a grocery for the chosen servings, FR-29 basics ignored,
    FR-21/28 sort and pick the best three.
    """
    raise NotImplementedError
