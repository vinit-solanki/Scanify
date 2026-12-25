# Scanify

**Understand any food label in seconds.** Photograph the back of a pack (or paste its text) and
Scanify reads the nutrition table and ingredient list, scores the product for your goal
(general health, diabetes or weight loss), flags your allergens and diet conflicts, and explains
every point of the score in plain language.

Runs entirely on free tiers: **Vercel** (web) + **Render** (API) + **Neon** (Postgres) +
**OpenRouter** free models (explanations). See [docs/DEPLOY.md](docs/DEPLOY.md).

v1 demo videos: [Demo 1](https://drive.google.com/file/d/1VJj1Ogb7y6-Tw4EtWxPeac3xX_11UnsC/view?usp=sharing) ·
[Demo 2](https://drive.google.com/file/d/1sqlzozO60WrQxOyxebflJkh0MMqnvaXb/view?usp=sharing)

## What it does

- **Photo or text in.** Photos are read on the user's device with Tesseract.js (WebAssembly), so
  scans take seconds even on a free server and the photo never leaves the phone. The server reads
  the photo itself only if the browser can't. Parsing repairs typical OCR misreads ("79" for
  "7g", "Omg" for "0mg", merged table columns).
- **Correct numbers.** Per-100 g and per-serving columns, kJ vs kcal, salt vs sodium, mg vs g,
  serving sizes, and physically impossible values rejected rather than scored.
- **Explainable scores.** Every product starts at 70; each adjustment (sugars, saturated fat,
  fibre, additives, processing...) is listed with its points. Also Nutri-Score (A–E) and a
  NOVA-style processing estimate.
- **Three goals.** General, diabetes (net carbs, sugars, number of added sugars, fast-digesting
  carbohydrates) and weight loss (energy density, protein share), switchable on any scan
  without re-uploading.
- **Personal alerts.** 14 major allergens, "may contain" warnings, vegetarian/vegan conflicts and
  additives of concern, matched against your saved preferences.
- **AI explanation.** A short, plain-language summary written by an LLM *from the computed
  analysis*, generated in the background so scans return immediately.
- **SaaS basics.** Accounts, password reset, scan history with search/filters/favourites, usage
  quotas, Free and Pro plans (Stripe, or simulated when no keys are set), CSV export, account
  deletion.

### Where AI is used (and where it isn't)

| Part | How | Why |
| --- | --- | --- |
| Reading the label | Tesseract OCR, in the browser (server fallback) | Free, private, fast on any server |
| Numbers, score, Nutri-Score, alerts | Deterministic rules in `backend/app/analysis` | Repeatable, testable, explainable; an LLM never decides a health score |
| "What this means" summary | LLM via OpenRouter, from the computed analysis only | Friendly wording; labelled "AI-written" in the UI |

If every model is down or rate-limited, users get a rule-based summary instead, so scans never
fail because of the AI. The model list is a comma-separated fallback chain (`LLM_MODEL`).

## Architecture

```
Browser (Tesseract.js) ──► Vercel (React SPA) ──/api/*──► Render (FastAPI) ──► Neon Postgres
                                                     └──► OpenRouter (background explanations)
```

Details, data model and scaling notes: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

| | |
| --- | --- |
| **Backend** | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 (async), Alembic, Argon2, PyJWT, Tesseract |
| **Frontend** | React 19, TypeScript, Vite, Tailwind CSS 4, TanStack Query, React Router, react-hook-form + zod |
| **Tests** | pytest (unit + API, SQLite or Postgres), Vitest + Testing Library |

## Run it locally

Prerequisites: Python 3.12+, [uv](https://docs.astral.sh/uv/), Node 20+, and
[Tesseract](https://github.com/UB-Mannheim/tesseract/wiki) (optional; text scans work without it).

**API** (http://127.0.0.1:8000, docs at `/api/v1/docs`):

```powershell
cd backend
Copy-Item .env.example .env   # then set LLM_API_KEY if you want AI explanations
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

SQLite is used by default and migrations run on startup. Without an `LLM_API_KEY` the app works
fully, with rule-based summaries.

**Web** (http://localhost:5173, proxies `/api` to the API):

```powershell
cd frontend
npm install
npm run dev
```

## Tests and checks

```powershell
cd backend; uv run pytest; uv run ruff check .
```

```powershell
cd frontend; npm run typecheck; npm run lint; npm test; npm run build
```

To run the backend suite against Postgres (as in production), point `TEST_DATABASE_URL` at an
empty database:

```powershell
cd backend; $env:TEST_DATABASE_URL = "postgresql://user:pass@localhost:5432/scanify_test"; uv run pytest
```

## Project layout

```
backend/
  app/
    analysis/       OCR text clean-up, nutrition parsing, ingredients, scoring, Nutri-Score, insights
    api/            FastAPI routes and dependencies
    core/           settings, security, errors, rate limiting, middleware, logging
    integrations/   Tesseract OCR, LLM (OpenRouter), email (SMTP)
    services/       auth, scans, plans and quotas, billing
    models/, db/    SQLAlchemy models and session
  migrations/       Alembic
  tests/            unit/ and api/ suites, real label photos in fixtures/
frontend/
  src/
    pages/          landing, auth, app (dashboard, scan, history, detail, settings, billing)
    components/     layout, report sections, UI primitives
    lib/            API client (token refresh, cold-start retries), queries, types
    auth/           session provider and route guards
docs/               architecture and deployment guides
```

## Disclaimer

Scanify provides general nutrition information, not medical advice. OCR can misread labels:
people with allergies should always check the pack itself.

## License

MIT
