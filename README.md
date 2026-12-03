<img width="294" height="99" alt="image" src="./frontend/assets/logo.jpg" />

A website where you type in what is actually in your fridge, flag what is about to go off, and get three recipes back. Built for students who cook for themselves and throw out food every week. The recipes are written by a local AI model that runs on your own computer with [Ollama](https://ollama.com): free, no account, no API key for the recipes.

How it works:

1: At the start of every visit, pick your kitchen basics (oil, salt, sugar, pepper, flour, butter, vinegar, water, dried herbs & spices) and appliances (stove, oven, microwave, pan, pot, blender). The choice is remembered in this browser and preselected next time.

2: Type in each ingredient with its quantity and unit (piece, g, kg, ml, l), for example "300 g spinach" or "3 pieces eggs"; without a unit the app asks for one. Tap the ingredients that need using up first, pick options if you like (easy weeknight or gourmet, dietary preferences, under 30 minutes, max calories, an optional wish such as "for a birthday party"), 1 to 6 servings

3: Press "Generate recipes"

4: Get three different recipes with the flavour idea, prep and cook time, ingredients grouped by component, steps with durations, nutrition estimates, a chef's note, tips and storage

Every recipe uses only what is on your list (no more than you entered, for the chosen servings), the basics and appliances you picked, and at least one ingredient marked "use first".

## Project structure

```
frontend/                  static website (HTML, CSS, JS), served by the backend
  leftover-cooking.css/js  intro and cooking animations (window.LeftoverAnimations)
  assets/                  logo and font
backend/
  app/
    main.py        FastAPI app: /api/* routes + serves frontend/
    config.py      settings from environment variables
    models.py      request/response schemas
    routers/       /api/ai-ideas, /api/generate-ai, /api/recipe-image, /api/ai-warmup
    services/      ai_recipe.py (Ollama: plan three dishes, write and check recipes),
                   ai_image.py (photo search), pantry.py (kitchen basics), names.py
    prompts/       the chef's system prompt and the app rules for it
  tests/           pytest tests
docs/              SRD (pdf, docx)
```

## Requirements

- A Mac with Apple Silicon (M1 or newer) and **at least 16 GB of memory**. The AI model
  (`qwen2.5:7b`, about 4.7 GB) runs on your own computer and writes three recipes at the
  same time. With 8 GB the 7b model gives no recipes and the smaller 3b model is too slow.
  This requirement only exists because the model runs locally; a model on a server would
  remove it.
- About 6 GB of free disk space for Ollama and the model.
- Docker Desktop with Compose 2.24 or newer, or Python with `uv` (see below).

## Run locally

1. Install Ollama and download the model (once):

   ```bash
   brew install ollama            # or the app from https://ollama.com/download
   brew services start ollama
   ollama pull qwen2.5:7b
   ```

2. Optional, for photos: get a free key by signing up at https://pixabay.com and opening
   https://pixabay.com/api/docs/ while logged in. Put it into `.env`:
   `PIXABAY_API_KEY=...`

3. Start the app:

   ```bash
   docker compose up --build
   ```

   or without Docker:

   ```bash
   cd backend
   uv sync
   uv run uvicorn app.main:app --reload
   ```

Open http://localhost:8000.

## How the recipes are made

- **Three different dishes**: one short request lets the AI plan three dishes at once, so
  they really differ (for example a pan dish, a soup and a bake). The code checks that they
  are not the same dish under different names. Then the three recipes are written at the
  same time, each card appears as soon as it is ready.
  Ollama only works on them at the same time if it allows parallel requests. To be sure,
  run `launchctl setenv OLLAMA_NUM_PARALLEL 3` once and restart the Ollama app
  (with Homebrew: `OLLAMA_NUM_PARALLEL=3 ollama serve`). Otherwise they run one by one.
- **Try 3 other recipes** asks for three new dishes from the same inputs.
- **Planned against your fridge**: the planning step lists every ingredient of each dish;
  dishes that need something you do not have (tortillas, sour cream, fresh basil) or an
  oven you did not pick are dropped before any recipe is written.
- **Checked in code**: only your ingredients plus the selected basics, at most the entered
  quantity (g/kg and ml/l are converted, 1 ml counts as 1 g, pieces only with pieces), only
  the selected appliances (also read from the steps: "fry in a pan" needs pan and stove),
  at least one "use first" ingredient, diets, time and calorie limits, not the same dish
  again. If a rule is broken, the model gets one more try with the problem named, but only
  if the first try took less than 30 seconds.
- **The chef's system prompt** is in `backend/app/prompts/chef_system_prompt.md` and can be
  edited there; `app_rules.md` adapts it to the app (one JSON answer, the fridge rule first).
- **Faster first recipe**: the model is loaded when the page opens and stays loaded for
  30 minutes (`OLLAMA_KEEP_ALIVE`).

## Photos

- **Pixabay** (default, free, `PIXABAY_API_KEY`): a real photo found by the dish name, then
  by its main ingredients. The page shows who took the photo and links to Pixabay. Searches
  are cached for 24 hours and photo links are only shown, never stored, as Pixabay requires.
  No two recipes on the page get the same photo.

Ollama's experimental image generation was removed in Ollama 0.32.6, so there are no
generated pictures.

## Settings (`.env`, all optional)

The app starts without a `.env` file. If `.env` exists in the project root, both
`docker compose up` and `uv run uvicorn` load it; variables already set in the
environment win.

| Variable | Default | |
|---|---|---|
| `OLLAMA_URL` | `http://localhost:11434` | Docker on a Mac: `http://host.docker.internal:11434` (set in `docker-compose.yml`) |
| `OLLAMA_MODEL` | `qwen2.5:7b` | `qwen2.5:3b` is faster but writes weaker recipes (for less than 16 GB RAM) |
| `OLLAMA_TIMEOUT_S` | `60` | longest wait for one model answer |
| `OLLAMA_NUM_CTX` | `8192` | context size; the chef prompt is long |
| `OLLAMA_KEEP_ALIVE` | `30m` | how long the model stays loaded |
| `IMAGE_SOURCE` | `pixabay` |
| `PIXABAY_API_KEY` / `PEXELS_API_KEY` | empty | without a key there are no photos |

Tests: `cd backend && uv run pytest`