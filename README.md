<img width="294" height="99" alt="image" src="./frontend/assets/logo.jpg" />

A website where you type in what is actually in your fridge, flag what is about to go off, and get three recipes back. Built for students who cook for themselves and throw out food every week.

How it works:

1: Type in your ingredients one by one

2: Tap the ones that need using up first

3: Press generate

4: Get up to three recipes, ranked by how much of your fridge they clear

Every recipe uses only what is on your list. Pantry basics (salt, pepper, sugar, oil, flour, butter, vinegar, water and dried spices) are assumed.

## Project structure

```
frontend/          static website (HTML, CSS, JS), served by the backend
  assets/          images such as the logo
backend/
  app/
    main.py        FastAPI app: /api/* routes + serves frontend/
    config.py      settings from environment variables
    models.py      request/response schemas (SRD FR-2, FR-3, FR-22, ...)
    routers/       API endpoint: /api/generate
    services/      spoonacular.py (API client), pantry.py (assumed basics),
                   filters.py (the rules), recipe_service.py, names.py, units.py
  tests/           pytest tests
docs/              SRD (pdf, docx)
```

## Run locally

```bash
cp .env.example .env          # add your Spoonacular API key
cd backend
uv sync
uv run uvicorn app.main:app --reload --env-file ../.env
```

Open http://localhost:8000. Alternatively run everything with `docker compose up`.

## Local AI (optional)

Besides the Spoonacular recipe database, the page can ask a local AI model for a recipe
("Local AI" switch next to Servings, endpoint `POST /api/generate-ai`). It runs on your
own computer with [Ollama](https://ollama.com), costs nothing and needs no API key.

```bash
brew install ollama
brew services start ollama
ollama pull qwen2.5:3b
```

Pictures for AI recipes (set in `.env`):

- `IMAGE_SOURCE=pexels` (default, free): a real photo from Pexels, found by the dish name.
  Get a free API key at https://www.pexels.com/api/ and add `PEXELS_API_KEY=...`.
  The page credits the photographer and links to Pexels, as Pexels requires.
- `IMAGE_SOURCE=ollama`: Ollama paints the dish (`ollama pull x/flux2-klein`). Experimental,
  macOS only, needs the Ollama app from ollama.com (not Homebrew), about 13 GB of memory
  (a Mac with 24 GB or more) and takes much longer. If it fails, a Pexels photo is used
  when a key is set.

The recipe shows first; the picture follows when it is ready. The AI model is loaded when
the page opens and stays loaded for 30 minutes (`OLLAMA_KEEP_ALIVE`), so only the very
first recipe waits for loading.

With the local AI the page works like fromyourfridge.com:

- **By ingredients** or **Describe it** (free text, e.g. "finger food for a birthday party
  with 10 guests"). Describing always uses the AI; the recipe database needs a list.
- Options: recipe style (easy weeknight / gourmet), dietary preferences, under 30 minutes,
  max calories per serving.
- Recipes come with the flavour idea, prep/cook time, ingredients grouped by component,
  steps with durations, nutrition estimates, a chef's note, tips and storage.
- **Try another recipe** asks for a different dish from the same inputs.

The chef's system prompt is in `backend/app/prompts/chef_system_prompt.md` and can be edited
there; `app_rules.md` adapts it to the app (one JSON answer, the fridge rule comes first).
The backend checks every answer in code (only your ingredients plus pantry basics in
ingredient mode, diets, time and calorie limits, not the same dish again) and asks the model
once more if a rule is broken.
Settings (in `.env`, optional): `OLLAMA_URL`, `OLLAMA_MODEL` (default `qwen2.5:3b`),
`OLLAMA_TIMEOUT_S` (default 180). In Docker, `docker-compose.yml` already points the
app to Ollama on the Mac (`http://host.docker.internal:11434`).

Tests: `cd backend && uv run pytest`
