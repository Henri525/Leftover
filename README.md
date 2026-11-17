<img width="294" height="99" alt="image" src="./frontend/assets/logo.jpg" />

A website where you type in what is actually in your fridge, flag what is about to go off, and get three recipes back. Built for students who cook for themselves and throw out food every week. The recipes are written by a local AI model that runs on your own computer with [Ollama](https://ollama.com): free, no account, no API key for the recipes.

How it works:

1: Type in your ingredients one by one, or describe what you want to cook ("finger food for a birthday party with 10 guests")

2: Tap the ingredients that need using up first, pick options if you like (easy weeknight or gourmet, dietary preferences, under 30 minutes, max calories)

3: Press "Generate recipes"

4: Get three different recipes with the flavour idea, prep and cook time, ingredients grouped by component, steps with durations, nutrition estimates, a chef's note, tips and storage

In ingredient mode every recipe uses only what is on your list. Pantry basics (salt, pepper, sugar, oil, flour, butter, vinegar, water and dried spices) are assumed.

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
                   ai_image.py (photo search), pantry.py (assumed basics), names.py
    prompts/       the chef's system prompt and the app rules for it
  tests/           pytest tests
docs/              SRD (pdf, docx)
```

## Run locally

1. Install Ollama and download the model (once):

   ```bash
   brew install ollama            # or the app from https://ollama.com/download
   brew services start ollama
   ollama pull qwen2.5:3b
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
   uv run uvicorn app.main:app --reload --env-file ../.env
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
- **Checked in code**: only your ingredients plus pantry basics in ingredient mode, diets,
  time and calorie limits, not the same dish again. If a rule is broken, the model gets one
  more try with the problem named.
- **The chef's system prompt** is in `backend/app/prompts/chef_system_prompt.md` and can be
  edited there; `app_rules.md` adapts it to the app (one JSON answer, the fridge rule first).
- **Faster first recipe**: the model is loaded when the page opens and stays loaded for
  30 minutes (`OLLAMA_KEEP_ALIVE`).

## Photos

- **Pixabay** (default, free, `PIXABAY_API_KEY`): a real photo found by the dish name, then
  by its main ingredients. The page shows who took the photo and links to Pixabay. Searches
  are cached for 24 hours and photo links are only shown, never stored, as Pixabay requires.
  No two recipes on the page get the same photo.
- **Pexels**: only for keys issued before autumn 2026 (`PEXELS_API_KEY=...`,
  `IMAGE_SOURCE=pexels`); Pexels has paused new keys.

Ollama's experimental image generation was removed in Ollama 0.32.6, so there are no
generated pictures.

## Settings (`.env`, all optional)

| Variable | Default | |
|---|---|---|
| `OLLAMA_URL` | `http://localhost:11434` | Docker on a Mac: `http://host.docker.internal:11434` (set in `docker-compose.yml`) |
| `OLLAMA_MODEL` | `qwen2.5:3b` | `qwen2.5:7b` writes better recipes with 16 GB RAM or more |
| `OLLAMA_TIMEOUT_S` | `300` | per model call |
| `OLLAMA_NUM_CTX` | `8192` | context size; the chef prompt is long |
| `OLLAMA_KEEP_ALIVE` | `30m` | how long the model stays loaded |
| `IMAGE_SOURCE` | `pixabay` | or `pexels` |
| `PIXABAY_API_KEY` / `PEXELS_API_KEY` | empty | without a key there are no photos |

Tests: `cd backend && uv run pytest`
