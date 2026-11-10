<img width="294" height="99" alt="image" src="./frontend/assets/logo.jpg" />

A website where you type in what is actually in your fridge, flag what is about to go off, and get three recipes back. Built for students who cook for themselves and throw out food every week.

How it works:

1: Type in your ingredients one by one

2: Tap the ones that need using up first

3: Press generate

4: Get three recipes, ranked by how much of your fridge the clear

## Project structure

```
frontend/          static website (HTML, CSS, JS), served by the backend
  assets/          images such as the logo
backend/
  app/
    main.py        FastAPI app: /api/* routes + serves frontend/
    config.py      settings from environment variables
    models.py      request/response schemas (SRD FR-2, FR-3, FR-22, ...)
    routers/       API endpoints: /api/generate, /api/image
    services/      spoonacular.py, ollama_client.py, filters.py, units.py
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

Open http://localhost:8000. Ollama must be running (`ollama serve`), or use `docker compose up`.

Tests: `cd backend && uv run pytest`
