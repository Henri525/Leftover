# Change list 1.2 (21 November 2026)

What changed in the code after the test findings in `docs/TEST_FINDINGS.md` (branch `testing/muaz`), and what the SRD and SDD still need. The decisions marked **Decide** are proposals; the team has to confirm them.

## 1. Fixed in the code (the app now follows the SRD)

| Finding | Requirement | Now |
|---|---|---|
| D-1 Appliances never checked | FR-12, NFR-1 | Recipes that need an appliance the user did not select are refused. Appliances are also read from the steps ("fry in a pan" needs pan and stove). |
| D-2 Quantities never checked | FR-20, FR-26 | A recipe may use at most the entered quantity of each grocery for the chosen servings. g/kg and ml/l are converted. |
| D-3 Flagged groceries too strict | FR-13, NFR-2 | At least one flagged grocery, not all. |
| D-4 Servings 1–20 | FR-43 | 1 to 6. |
| D-5 Default 2 servings | FR-44 | 1. |
| D-6 Planned dishes need missing groceries | FR-11, FR-35 | Every planned dish lists its ingredients. Dishes that need something the user does not have, or an oven they did not select, are dropped before any recipe is written. If nothing fits, the page names what the dishes would have needed. |
| D-7 Appliance list incomplete | FR-17 | Taken from the model's list and from the steps. |
| Missing: quantity and unit field | FR-6, FR-8, FR-22, FR-32, FR-37, FR-42 | Every grocery needs a quantity > 0 and a unit (piece, g, kg, ml, l). Tap the amount to change it. |
| Missing: step for basics and appliances | FR-1 to FR-3, FR-50 | First step of every visit, preselected from the last visit (kept in the browser). |
| Refusal at generate | FR-30, FR-33, FR-36, FR-40 | Checked again when generate is pressed; all refused groceries in one message with the reason. Describe-only mode removed: groceries are always required. |
| Order of recipes | FR-21 | Recipes with more flagged groceries first. |
| 5-minute wait | NFR-5 | The model gets at most 60 s per answer; a second try only starts within the first 30 s. |

## 2. SRD changes for Analysis

- **FR-2**: add *dried herbs and spices* (with baking powder and the like) as a ninth basic. Herbs count only when dried, not fresh.
- **FR-27**: replace "up to six candidate recipes" with "three planned dishes, and one recipe for each" (SDD AD-13).
- **FR-28**: "the best three" now orders at most three recipes.
- **FR-45**: the model gives each grocery in the unit the user entered; the system converts g/kg and ml/l itself; 1 ml counts as 1 g [ASSUMPTION]. A grocery in another kind of unit (g instead of piece) is asked for again once.
- **FR-47, FR-48 (language)**: delete. Recipes and messages are in English. Remove "language" from NFR-6 too.
- **FR-23, FR-46**, **Decide**: the app accepts any name of letters and does not translate or refuse unknown names (SDD AD-2). Proposal: delete FR-46; reword FR-23 to "accept names typed in German or English" without translation, or delete it.
- **FR-51, NFR-7**: a photo from Pixabay is loaded for each shown recipe (not generated, not on click). NFR-7: a photo within 25 s, otherwise the recipe without photo (FR-52).
- **NFR-3**: besides basics, appliances, groceries and servings, the model also receives the options the user picks (style, diets, under 30 minutes, max calories, optional wish). Pixabay receives the recipe title and ingredient names, nothing about the user.
- **NFR-5**, **Decide**: 30 s is not always reached with the local model. Proposal: "within 60 seconds in at least 95 percent of requests, on the demo laptop (Apple M2 Pro, 16 GB) with the model loaded".
- **New requirements** (decisions, not in the case): recipe style (easy weeknight / gourmet), diets, at most 30 minutes, max calories per serving, an optional wish, "Try 3 other recipes". The wish never allows other ingredients or appliances.

## 3. SDD: done and still open

Done in `docs/SDD.tex`: physical split, AD-1 (reasons), AD-2 (names compared by words), AD-3 (local Ollama), AD-4 (60 s, retry within 30 s), AD-5 (Pixabay), new AD-13 (plan first), time paragraph, ICandidates and the Language Model Gateway row.

Still open for Design:
- Insert AD-7 to AD-12 from `docs/SDD_testing_decisions.tex` (marked in the file after AD-6).
- Remove "language" everywhere (Visit Store, AD-1, AD-6, Section 2.2).
- The Ingredient List component no longer exists (AD-2); the Image Model is now Pixabay. Tables in 1.1, 2.1 and 3 still name both.
- Figures 1 to 3 (layers, components, sequence) still show the old design: cloud model, local Image Model, six candidates, identifiers.

## 4. Tests

Backend: 116 tests pass, ruff is clean; `tests/test_api.py` needs FastAPI installed. New tests cover FR-8/30/32/42/43/44, FR-11 with selected basics, FR-12, FR-13, FR-20, FR-29, FR-45 (g/kg, ml/l, wrong kind of unit), D-6 and D-7. The browser flow was tested with a fake model, not yet with real Ollama.
