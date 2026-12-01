# Test findings

Status: 28 November 2026 (second regression round, after PR #10 to #12) · Tester: Muaz

Defects D-1 to D-9 are fixed: every test that proved them passes on `main`. Four new defects
were found on 28 November: D-10 while re-testing the D-9 fix, D-11 to D-13 in the 20-input
system test with `qwen2.5:7b`. Each has a test marked `xfail(strict=True)`. Every expected result in the tests comes from
the SRD (`docs/SRD.pdf`, decisions in `docs/SRD_2.0_status.md`), not from the code.
Run `cd backend && uv run pytest` to reproduce.

## Second regression round (28 November 2026)

The whole suite was run against `main` after Henri's fixes of D-8, D-9 and V-5 (DECIDE-11),
the switch to `qwen2.5:7b` (DECIDE-15) and the new photo matching. The tester's test files
were not changed by these fixes (only a comment, 3b to 7b): no expected result was weakened,
no test skipped or deleted.

| Result | 23 Nov | 28 Nov |
| --- | --- | --- |
| Whole suite | 159 pass, 4 fail on purpose (D-8, D-9) | 173 pass, 0 fail; with the new tests below: 177 pass, 4 expected failures (D-10 to D-13) |
| Branch coverage | 75% | 80% |
| Mutation score | 16 of 18 (89%) | 22 of 22 (100%): 4 new mutants for the new fixes, and M-5 and M-15 are now killed |
| Lint (`ruff check`) | pass | pass |

| # | Status |
| --- | --- |
| D-8 Dried herbs and spices, oregano, chili not a basic (FR-2, FR-29) | Fixed, 3 tests pass; mutant M-20 killed |
| D-9 Unit problem blamed on "your settings" (FR-36, FR-45) | Fixed, test passes; mutant M-21 killed. The new advice text has defect D-10 |
| V-5 "chicken stock" counted as the user's chicken (DECIDE-11, NFR-1, NFR-2) | Fixed, team tests pass; mutant M-19 killed. Remaining cases below |

### New defect

| # | Defect | SRD | Test | Where in the code | Who acts |
| --- | --- | --- | --- | --- | --- |
| D-10 | The D-9 message always ends with "enter it in g instead". If the user entered the grocery in g already (eggs 500 g, the AI gives 3 pieces), the advice asks for what the user did. Same for kg. | FR-36 | `tests/test_messages.py::test_d10_unit_advice_fits_the_entered_unit`, marked `xfail(strict=True)` so CI stays green; it turns red as a reminder once D-10 is fixed, then remove the marker | `app/services/ai_recipe.py`: `WRONG_UNIT` | Developers |

### Name matching after the V-5 fix (exploratory test, `app/services/names.py`)

Checked by hand with pairs of names; no requirement text gives these cases, so they are
observations for the team, not defects.

| Kind | Pairs | Effect |
| --- | --- | --- |
| Counted as the same food, but is another | potatoes / sweet potatoes, cream / ice cream, (beans / green beans) | A recipe can be kept although the user lacks the ingredient (NFR-1 risk) |
| Counted as another food, but the user has it | lemon / lemon juice, lemon / lemon zest, lime / lime juice, carrots / carrot sticks | Recipe dropped for nothing; "Nothing fits yet" more often (no rule broken) |
| Typos and synonyms | tomatoe / tomato, aubergine / eggplant, courgette / zucchini | Not understood. FR-24 asks for this; `SRD_2.0_status.md` proposes deleting FR-24 |
| Correct | chicken / chicken stock, tomato / tomato paste, milk / coconut milk, garlic / garlic powder, chicken / chicken thighs, oil / olive oil, eggs / egg whites | As intended |

### New tests (28 November 2026)

| Test | Checks | Why |
| --- | --- | --- |
| `test_extra_features.py` (3 tests) | A recipe must use at least 2 of the user's groceries (1 if only 1 is entered); low-carb drops recipes over 35 g carbs per serving, 35 g is kept | Extra features adopted as FR-53+ (DECIDE-6). Closes M-5 and tests the 2-groceries rule in the check itself (M-22) |
| `test_ai_failures.py::test_t34_missing_model_is_told_apart_from_ollama_off` | "Model not downloaded" and "Ollama not running" give different notices; the first names the model | FR-34 with DECIDE-12 (setup hints kept). Closes M-15 |
| `test_messages.py::test_d10_unit_advice_fits_the_entered_unit` | D-10 above | FR-36 |
| D-11, D-12, D-13 tests | See the system test below | Defects found with the real model, reproduced with the fake model so they run in CI |

### Requirements after the SRD 2.0 decisions (code check, 28 November 2026)

| Requirement | Decision | Test result |
| --- | --- | --- |
| FR-23, FR-46, FR-47, FR-48, FR-28 | Deleted (DECIDE-1, -2, -3) | No test needed; T-23, T-46 to T-48, T-28 closed |
| FR-27 "three planned dishes, then one recipe for each" | Reworded (DECIDE-3) | Covered by team tests `test_ai_ideas_returns_three_dishes` and `test_recipe_prompt_names_the_planned_dish` |
| NFR-3 Privacy | Kept (DECIDE-9 dropped) | Code check passes: no login, account or upload field; the device keeps only basics and appliances (`localStorage`, FR-50). The model also gets the options and the wish (FR-53+). Pixabay gets the dish title and up to two grocery names; accepted, as the app is only used internally. Browser check of the network tab still open |
| NFR-6 Data retention | "language" removed (DECIDE-1) | Code check passes for the page: groceries, servings and options are kept in `sessionStorage`, so they are gone when the tab is closed (confirmed in S-11). Server logs keep the AI's dish titles and the photo cache keeps searches for 24 h; accepted (DECIDE-9 dropped) |
| FR-53+ extra features | Adopted (DECIDE-6) | Photo and credit, options, diets, under 30 min, max calories, wish, "Try 3 other recipes", "also need", warm-up and the 2-groceries rule have tests. Without a test: quick add and the preselected kitchen (page only, browser check) |

### System test with the real model: 20 inputs, `qwen2.5:7b` (28 November 2026)

`backend/systemtest/run_20_inputs.py` sends 20 different fridges to the running app the way the
page does (plan three dishes, then write the three recipes at the same time) and checks every
recipe with its own simple rules, not with the app's code. Unclear cases were checked by hand.
Full results: `docs/system_tests/nfr_run_2026-11-28_1647.md`; the 5 failing inputs again with
the server log: `nfr_run_2026-11-28_1732.md` and `server_log.txt`. Run on the tester's PC (GPU)
with other programs open, so the times may be a little high.

| Requirement | Target | Result | Verdict |
| --- | --- | --- | --- |
| NFR-1 Correctness | no recipe with an ingredient or appliance outside the input | 0 of 40 recipes (20 cases checked by hand: spices like paprika and cumin, "blend with a fork", "simmer" in a pan; all fine) | Pass |
| NFR-2 Completeness | every recipe uses a flagged grocery | 0 of 40 recipes without one | Pass |
| NFR-5 Response time (60 s, DECIDE-4) | at most 1 of 20 over 60 s | 4 of 20 over 60 s (62 to 75 s); 3 of these 4 ended with 0 recipes after retries. Inputs with recipes: mostly 20 to 50 s | Fail, mainly caused by D-11 |
| FR-14 / FR-19 Three recipes, or say how many | 3 recipes per input | 40 of 60 recipes; 5 of 20 inputs got 0 recipes | See D-11 |

Compared with `qwen2.5:3b` (21 and 23 Nov: 26 to 36 s, one 5-minute timeout, 0 recipes in the
chicken case), 7b is faster and gives recipes more often.

#### New defects from this run

| # | Defect | SRD | Test (xfail) | Where in the code | Who acts |
| --- | --- | --- | --- | --- | --- |
| D-11 | Without a pan, almost no recipe comes back. All 5 inputs with 0 recipes had no pan selected (stove with pot and/or oven). The planning step plans "pan dish" and "skillet" dishes anyway, and the AI writes pan steps; the check then refuses them ("It needs pan"), the retry switches to a microwave or blender, also not selected. The retries are also why NFR-5 failed. | FR-12, FR-27, FR-14 | `tests/test_recipe_rules.py::test_d11_no_pan_means_no_pan_dishes_are_planned` | `app/services/ai_recipe.py`: `pick_ideas()` checks only the oven (`OVEN_DISHES`), not the pan or other appliances | Developers |
| D-12 | When recipes are refused for a missing appliance, the message says "could not write a recipe that fits all your settings. Try again or loosen one", although no option was set. The reason (the pan) is not named. | FR-36 | `tests/test_messages.py::test_d12_missing_appliance_is_named_not_settings` | `app/services/ai_recipe.py`: appliance problems end in `NO_FITTING_RECIPE` | Developers |
| D-13 | The basic "pepper" (black pepper) is taken for the user's grocery "bell pepper": the check demands "Give pepper in piece", the recipe is refused, and the user is told to enter bell pepper "in g instead". | FR-29, FR-45 | `tests/test_recipe_rules.py::test_d13_basic_pepper_is_not_the_users_bell_pepper` | `app/services/names.py` / `check()` in `ai_recipe.py`: "pepper" matches "bell pepper" | Developers |

#### Recipe quality with 7b (DECIDE-15)

Better than 3b, but the observations of 23 November remain, so DECIDE-15 is not solved by the
larger model alone: one serving still uses the whole fridge (10 scrambled eggs, 1 l milk,
6 tortillas, 500 g rice with 6 eggs); cooking mistakes (500 g rice in "1.5 cups of water",
a banana milk shake heated in the microwave); titles that do not fit ("Onion and Rice Soup"
with 400 g chicken, cooked like a risotto). "feta cheese" is refused when the user entered
"feta" (too strict, like "lemon juice" above).

### Browser checks with `qwen2.5:7b` (28 November 2026)

| Test | What was done | Result | Verdict |
| --- | --- | --- | --- |
| T-7 (FR-7) | eggs, rice, spinach; spinach marked "use first" | Spinach shows an orange dot, colour and "Use first" label; a note explains the mark | Pass |
| T-14 (FR-14) | Same input, all basics, stove, pan, pot | 3 recipe cards, each with spinach highlighted (NFR-2 visible); about 21 s in total | Pass |
| T-18 (FR-18) | potatoes, eggs, cheese (eggs, cheese flagged); stove, pot, oven, no pan | No invalid recipe shown, but 0 recipes and "fits all your settings" although no option was set: D-11 and D-12 seen by the user | Pass for FR-18; shows D-11, D-12 |
| T-N3 (NFR-3) | Developer tools, Network tab, one Generate | 7 requests, all to `http://localhost:8000` (127.0.0.1): `ai-ideas`, 3 x `generate-ai`, 3 x `recipe-image`. The photo search is passed on by the server to Pixabay (no key set on the tester's PC, so nothing left the PC); accepted, DECIDE-9 | Pass |
| T-N6 (NFR-6) | Closed the tab, opened the page again | Kitchen kept (FR-50); fridge empty, no recipes, servings 1, options at default. "Quick add" is a fixed list, nothing remembered | Pass |
| T-N4 (NFR-4) | Ollama quit, Generate pressed 10 times | Notice in 10 of 10 tries, 14 words, says what to do; 0 recipes, no crash | Pass |
| Quick add (FR-53+) | Used on the page | Adds the grocery with its usual unit; shows only groceries not yet in the fridge | Pass |

Observation: in one run the three dishes were nearly the same ("Spinach Rice", "Spinach and Rice
Bowl", "One-Pot Spinach and Rice"); the next run gave three different dishes (frittata, fried
rice, soup). The rule against near-identical dishes does not catch every case.

### Still to test

- Regression after the fixes of D-10 to D-13: the tests turn red (strict xfail); remove the
  markers, run `uv run pytest` and `systemtest/run_20_inputs.py` again. NFR-5 should be measured
  again then, with no other programs open on the PC.
- Acceptance test with fellow students (validation).

## Regression round (23 November 2026)

The tester's 33 tests were run against the new `main`. Their inputs were updated because a
grocery now needs a quantity and a unit (FR-8, FR-42); no expected result was changed.

| Result | Before the fix (21 Nov) | After the fix (23 Nov) |
| --- | --- | --- |
| Tester's tests | 28 pass, 5 fail (D-1 to D-5) | 33 pass; 4 new tests fail on purpose for the new defects D-8 and D-9 |
| Whole suite | 132 tests | 158 pass |
| Mutation score (`mutation/run_mutants.py`) | 13 of 15 (87%) | 16 of 18 (89%); 3 new mutants for the new appliance check, amount check and default servings, all killed |

| # | Status |
| --- | --- |
| D-1 Appliances not checked (FR-12) | Fixed, test passes |
| D-2 Amounts not checked (FR-20) | Fixed, test passes |
| D-3 Flagged rule too strict (FR-13) | Fixed, test passes |
| D-4 7 servings accepted (FR-43) | Fixed, test passes |
| D-5 Default 2 servings (FR-44) | Fixed, test passes |
| D-6 Planned dishes need missing groceries | Fixed: confirmed in the system test (S-8 below) |
| D-7 Appliance list incomplete (FR-17) | Fixed in the code (appliances also read from the steps); a blender read from the steps was refused in S-8 |
| Quantity field, kitchen step (FR-1 to FR-3, FR-6, FR-50) | Built and confirmed in the system test (S-6, S-7) |

### New defect

| # | Defect | SRD | Failing test | Where in the code | Who acts |
| --- | --- | --- | --- | --- | --- |
| D-8 | The selected basic "Dried herbs & spices" is not recognised under its own name, and the spice list misses common dried spices: recipes using "dried herbs and spices", oregano or "dried chili peppers" are refused as if the user lacked them. In S-8 and S-10 this dropped planned dishes and forced retries. | FR-2 (ninth basic from `docs/CHANGES_1.2.md`), FR-29 | `tests/test_recipe_rules.py::test_d8_selected_dried_herbs_are_a_basic` (3 cases) | `app/services/pantry.py`: `basics_of()` knows "dried herbs", "spices", "chili flakes" but not "dried herbs and spices", "oregano", "dried chili peppers" or "chili" | Developers |
| D-9 | When the AI keeps giving a grocery in the wrong kind of unit (tomatoes in g although entered as pieces), the recipe is lost and the page says "could not write a recipe that fits all your settings", although no option was set. The message names the wrong reason. | FR-36, FR-45 | `tests/test_messages.py::test_d9_unit_problem_is_named_not_settings` | `app/services/ai_recipe.py`: unit problems end in `NO_FITTING_RECIPE` instead of a message naming the grocery and unit | Developers |

### System tests with the real Ollama (23 November 2026, GPU)

| Test | What I did | Result |
| --- | --- | --- |
| S-6 | Opened the page | Step 1 of 2 asks for kitchen basics (8 from FR-2 plus dried herbs & spices) and the 6 appliances (FR-1 to FR-3) |
| FR-50 | Turned the oven off, continued, reloaded the page | Selection kept after reload: "Appliances: stove, pan, pot" |
| S-7 | Added eggs without a quantity, then with 6 piece | Without: refused with "eggs has no quantity" (FR-8, FR-36), shown at the bottom of the card again; with: accepted (FR-6, FR-22) |
| S-8 | Eggs 6 piece, chicken 400 g, tomatoes 3 piece, cheese 200 g; chicken flagged; oven off | 3 recipes after 20, 23 and 26 s (on 21 Nov: 0 recipes in 2 of 2 runs). Planning dropped dishes needing bread, garlic (D-6 fix works). A recipe needing a blender was refused and rewritten (FR-12 in the real app). No oven recipe. Still: "sauce" refused as a missing ingredient; "Quick Tomato Basil Sauce" is named after basil; D-8 above |

| S-9 | Changed the amount of eggs from 6 to 12; tried to add eggs without a quantity | Amount change works (FR-37); a grocery without a quantity never reaches the list, it is refused at once with its name. The backend also names every refused grocery in one answer (checked through the API), so FR-33 holds |
| S-10 | Eggs 12 piece, rice 500 g, spinach 300 g, tomatoes 4 piece; spinach and tomatoes flagged; 3 servings | Cards say "3 servings" (FR-25). Only 2 recipes came back and the page said "The AI managed 2 recipes this time" (FR-19). FR-21 (order by flagged groceries) could not be judged, as both recipes used both flagged groceries. The third recipe was lost over the tomato unit (D-9); a planned dish was dropped for "dried chili peppers" (D-8) |
| S-11 | Eggs 6 piece, rice 500 g; quit Ollama, pressed Generate; started Ollama, pressed Generate again | Notice "The local AI (Ollama) is not running…" (FR-34); the list stayed with the same amounts (FR-41); after restarting Ollama 3 recipes without re-typing. A new tab starts with an empty list but keeps the kitchen selection (NFR-6, FR-50). The planned "Egg Toast" was written without bread (D-6 fix holds) and lists stove, pan, pot as in its steps (D-7 fix holds) |

Quality observations from the real model (no SRD requirement broken, so not defects): titles that do not
fit the recipe ("Egg Toast" without toast, "Buttermilk Spinach Pancakes" without buttermilk, "Tomato
Basil Sauce" without basil); a single serving that uses the whole fridge (500 g rice and 6 eggs); cooking
mistakes (300 g water for 500 g rice). The rule checks only test rules, not whether a recipe makes sense;
this needs a person (acceptance test) or a rule the group adds to the SRD.

Open from the team's change list: the group decisions on NFR-5 (proposal: 60 s on the demo
laptop), FR-23 and FR-46, and the SRD update by Analysis.

The sections below are the findings of 23 and 21 November, kept for the record.

## Defects proven by failing tests (21 Nov, all fixed since)

| # | Defect | SRD | Failing test | Where in the code | Who acts |
| --- | --- | --- | --- | --- | --- |
| D-1 | A recipe needing an oven is shown when the user has only a pan. `check()` never checks appliances; they only go into the prompt. | FR-12 | `tests/test_recipe_rules.py::test_t12_recipe_needing_missing_appliance_is_dropped` | `app/services/ai_recipe.py`, `check()` (line 343); prompt line 282 | Developers: add an appliance check |
| D-2 | A recipe needing 4 eggs is shown when the user has 2. `check()` never compares amounts. | FR-20 | `tests/test_recipe_rules.py::test_t20_recipe_needing_more_than_entered_is_dropped` | `app/services/ai_recipe.py`, `check()` | Developers: add an amount check (needs the quantity field first) |
| D-3 | A recipe using one of two flagged groceries is dropped. The code demands every flagged grocery; the SRD asks for at least one. | FR-13 | `tests/test_recipe_rules.py::test_t13_recipe_with_one_of_two_flagged_is_kept` | `app/services/ai_recipe.py`, lines 361–365 (`missing_flagged`) | Group: fix the code or change the SRD |
| D-4 | 7 servings are accepted; the app allows 1 to 20. | FR-43 | `tests/test_boundaries.py::test_t43_servings_just_outside_are_refused[7]` | `app/models.py`, line 133 | Group: 1–6 or 1–20 |
| D-5 | The default is 2 servings. | FR-44 | `tests/test_boundaries.py::test_t44_no_servings_means_one` | `app/models.py`, line 133 | Group: 1 or 2 |

## Found in system tests (real app in the browser, real Ollama on GPU, 21 Nov 2026)

| # | Finding | SRD | How to reproduce | Who acts |
| --- | --- | --- | --- | --- |
| D-6 | With eggs, chicken, tomatoes and cheese, 0 usable recipes in 2 of 2 runs. The planning step picks dishes the fridge cannot make (fajitas, skewers, stew); the AI then adds basil, sour cream or lemon juice, and repeats the same mistake on the retry. The rule check correctly refuses them, so the user gets nothing. | FR-14, NFR-5 | Enter those four, flag chicken, Generate; watch `AI try` lines in the server log | Developers: make the planning step use only the fridge, or plan a new dish instead of retrying the same one |
| D-7 | A recipe card says "Needs stove", but a step heats oil "in a non-stick pan"; the pan is not listed. Matters once the appliance check (D-1) exists. | FR-17 | Eggs, rice, spinach; spinach flagged; open "Buttermilk Spinach Pancakes" (AI output varies) | Developers: derive appliances from the steps, or check that they match |
| NFR-5 | Response time: 8 s (3 recipes), then a 5-minute timeout (0 recipes), then 36 s (0 recipes). The code waits up to 300 s per try, so the 30 s target in the SRD is not what the app is built for. | NFR-5 | Runs above | Group: relax NFR-5 or change the setup |

Observations (no SRD requirement broken): the "Add at least one ingredient first." message appears at the bottom while the page jumps to the input at the top, so a user can miss it; a recipe titled "Buttermilk Spinach Pancakes" contains no buttermilk; "sauce" in a stew made from the user's tomatoes was rejected as a missing ingredient, which may be too strict.

Confirmed in the real app: the AI-unavailable notice (FR-34, 14 words), the "nothing fits" message with a reason (FR-35, FR-36), refusing generate without groceries (FR-30), removing and unflagging groceries (FR-38, FR-39), and never showing a recipe with a missing ingredient (FR-11).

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

## SDD does not match the code

For whoever keeps the SDD (`docs/SDD.tex`, Section 1.2):

| SDD | SDD says | Code does |
| --- | --- | --- |
| AD-2 | Ingredients are checked by identifiers from a fixed ingredient list; matching by name is explicitly rejected | Matches names (`app/services/names.py`, `check()` in `ai_recipe.py`) |
| AD-3 | A cloud Language Model through an API | A local model with Ollama (`qwen2.5:3b`) |
| AD-4 | The gateway gives up after 25 seconds, so NFR-5 (30 s) can hold | Waits up to 300 seconds per try (`OLLAMA_TIMEOUT_S` in `app/config.py`); seen as a 5-minute timeout in the system test |

The tester's decisions on how Leftover is tested are drafted as AD-7 to AD-12 in
`docs/SDD_testing_decisions.tex`, ready to paste after AD-6.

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
