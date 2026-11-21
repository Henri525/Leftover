# Test findings

Status: 21 November 2026 (updated 12:00) · Tester: Muaz · Branch: `testing/muaz`

The core of Leftover works and handles AI failures well. Five defects are proven by failing
tests. Every expected result in the tests comes from the SRD (`docs/SRD.pdf`), not from the code.
Run `cd backend && uv run pytest` to reproduce them.

## Defects proven by failing tests

| # | Defect | SRD | Failing test | Where in the code | Who acts |
| --- | --- | --- | --- | --- | --- |
| D-1 | A recipe needing an oven is shown when the user has only a pan. `check()` never checks appliances; they only go into the prompt. | FR-12 | `tests/test_recipe_rules.py::test_t12_recipe_needing_missing_appliance_is_dropped` | `app/services/ai_recipe.py`, `check()` (line 343); prompt line 282 | Developers: add an appliance check |
| D-2 | A recipe needing 4 eggs is shown when the user has 2. `check()` never compares amounts. | FR-20 | `tests/test_recipe_rules.py::test_t20_recipe_needing_more_than_entered_is_dropped` | `app/services/ai_recipe.py`, `check()` | Developers: add an amount check (needs the quantity field first) |
| D-3 | A recipe using one of two flagged groceries is dropped. The code demands every flagged grocery; the SRD asks for at least one. | FR-13 | `tests/test_recipe_rules.py::test_t13_recipe_with_one_of_two_flagged_is_kept` | `app/services/ai_recipe.py`, lines 361–365 (`missing_flagged`) | Group: fix the code or change the SRD |
| D-4 | 7 servings are accepted; the app allows 1 to 20. | FR-43 | `tests/test_boundaries.py::test_t43_servings_just_outside_are_refused[7]` | `app/models.py`, line 133 | Group: 1–6 or 1–20 |
| D-5 | The default is 2 servings. | FR-44 | `tests/test_boundaries.py::test_t44_no_servings_means_one` | `app/models.py`, line 133 | Group: 1 or 2 |

When a defect is fixed, its test turns green. If the group changes the SRD instead, the test is
changed to match the new SRD.

## Not built yet

No test can pass until these exist. Developers build them, or the group drops them from the SRD.

| Missing | SRD | Where |
| --- | --- | --- |
| Quantity and unit per grocery (blocks about 10 FRs, including D-2) | FR-6, 8, 20, 22, 26, 33, 37, 40, 42, 45 | `frontend/index.html` (name field only); `app/models.py` line 27 says "Optional until the frontend has the fields" |
| First step to select kitchen basics and appliances | FR-1 to FR-4 | `frontend/`; the backend already accepts `appliances` |
| Language choice (German or English) | FR-47 | removed from `app/models.py` |
| Remembering basics and appliances on the device | FR-50 | `frontend/script.js` uses `sessionStorage` (this visit only) |
| Message naming a grocery the AI cannot interpret | FR-46 | not in the code |

## Cleanups

- Delete `app/services/spoonacular.py` (unused since the switch to Ollama, 0% test coverage).
- Delete the six committed `.bak` files in `backend/app/` and `frontend/`.
- README: add Windows setup (`uv sync` needs `--python 3.12` on Windows).
- Two deprecation warnings in every test run (pytest-asyncio loop scope, FastAPI `TestClient`).

## Review of the existing tests

The 111 existing tests (52 test functions) were reviewed with the checklist from Lecture 6
("Reviewing the agent's tests"). No test is skipped or deleted and every import exists.
The rule checks are well tested: switching off the check for missing ingredients (FR-11)
on purpose makes 3 existing tests fail.

Suggestions for the authors (the team decides; the tester does not edit these files):

- Add `# FR-n` to each test that checks a requirement; today only 1 of 52 does.
- Messages are compared with the code's own text (for example
  `response.message == ai_recipe.NO_AI_RECIPE`), so any wording passes. Replacing the
  "no recipe" message with the bare word "Error." left all 111 tests green.
  Closed by the new `tests/test_messages.py` (FR-35, FR-36), which fails on that change.
- A few asserts pass for almost any value, e.g. `assert recipe.tips and recipe.storage`.
- `pytest.importorskip("fastapi")` in `tests/test_api.py` would skip the file silently;
  FastAPI is always installed, so it can be removed.

## Mutation testing

15 small deliberate bugs ("mutants") were put into the key rules, one at a time, and all tests
were run after each (Lecture 6, "Mutation Analysis"; only key rules, as in MedChat AD-12).
Reproduce with `cd backend && uv run python mutation/run_mutants.py` (about a minute).

| Test suite | Mutants killed | Score |
| --- | --- | --- |
| Existing 111 tests only | 9 of 15 | 60% |
| With the new tests | 12 of 15 | 80% |
| After closing a gap found by mutation (recipes without steps, FR-16) | 13 of 15 | 87% |

Survivors:

- M-5: the low-carb limit can be raised from 35 g to 350 g carbs unnoticed. Diets are not in
  the SRD, so there is no requirement to test against; a test belongs with the diet feature.
- M-15: "model not downloaded" is reported as "Ollama not running". The user still gets a short
  notice (FR-34 holds), only the advice is less helpful; accepted as a harmless survivor.

## Works well (passing tests)

- Every kind of AI failure gives a short notice of at most 20 words and no recipes
  (`tests/test_ai_failures.py`, 11 tests; FR-34, FR-49, NFR-4).
- Recipes with an ingredient the user does not have are dropped; a large amount of a basic
  such as salt does not drop a recipe (`tests/test_recipe_rules.py`; FR-11, FR-29).
- When no recipe is left, the user is told so with a reason; every refusal (no grocery,
  quantity 0, quantity as text) states its reason (`tests/test_messages.py`; FR-35, FR-36).
- Servings 1 and 6 are accepted, 0 is refused; quantities 0, -1 and text are refused,
  0.01 is accepted; no appliances is accepted (`tests/test_boundaries.py`; FR-31, FR-32, FR-43).

Branch coverage of the backend: 71% before these tests, 75% after the AI-failure tests.
