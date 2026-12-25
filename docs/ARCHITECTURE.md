# Architecture

Scanify is a single FastAPI service and a static React app, sized to run well on free tiers and
designed so each piece can be scaled out later without a rewrite.

```
            ┌──────────────── Vercel (free) ────────────────┐
Browser ──► │ React SPA (static)   /api/* rewrite ──────────┼──► Render (free, Docker)
            └───────────────────────────────────────────────┘     FastAPI + Tesseract
                                                                    │        │
                                                     Neon Postgres ◄┘        └► OpenRouter
                                                     (free)                     (free LLMs, background)
```

The `/api/*` rewrite on Vercel makes the API same-origin for the browser, so the refresh-token
cookie is first-party (no third-party-cookie or CORS problems) and the Render URL never appears
in the client.

## Backend (`backend/app`)

| Layer | Responsibility |
| --- | --- |
| `api/` | HTTP only: routing, request/response schemas, auth and rate-limit dependencies |
| `services/` | Use cases: auth sessions, scans and quotas, plans, billing. Owns transactions |
| `analysis/` | Pure, synchronous domain logic. No I/O, fully unit-tested |
| `integrations/` | Outside world: Tesseract, the LLM, SMTP. Each fails soft |
| `core/` | Settings, security, errors, logging, middleware, rate limiting |
| `models/`, `db/` | SQLAlchemy models, async engine, Alembic migrations run on startup |

### Analysis pipeline (`analysis/pipeline.py`)

```
photo ─► OCR in the browser (Tesseract.js) ─► text, sent with source=image
          └─ if the browser can't: upload ─► server OCR (Tesseract, one 25 s budget)
text  ─► normalize (OCR repairs) ─► detect sections ─► parse nutrition ─► parse ingredients
      ─► allergens / diet / additives ─► score each goal ─► Nutri-Score ─► confidence ─► insights
```

- **OCR runs on the user's device.** Render's free instance has about a tenth of a CPU, too
  slow for Tesseract (a label took over 25 s). The browser runs the same engine as WebAssembly
  (`frontend/src/lib/ocr.ts`) with the same preprocessing (scale to 1600–2400 px, grayscale,
  auto-contrast, sharpen, and a binarized second pass when the first looks poor). A label reads
  in a few seconds, only text is uploaded, and the cost scales with users for free. Engine and
  English model (~7 MB, cached) are self-hosted under `/ocr/<version>/`.

- Nutrition parsing understands per-100 g vs per-serving columns, kJ/kcal, salt vs sodium and
  %DV. It repairs common OCR errors and drops physically impossible values instead of scoring
  them. Calories are estimated from macros only when unreadable, with a visible warning.
- Scoring starts every product at 70 and applies rule-based adjustments. Each one becomes a
  "factor" with points and a reason, which is what the UI's *Why this score* shows.
- The report for all three goals is computed in one pass, so switching goal is instant.
- Only the extracted text is stored. Photos normally never reach the server; when they do (the
  fallback), they are processed in memory and discarded.

### AI explanations (`integrations/llm.py`)

1. The scan is saved and returned straight away with a rule-based explanation and
   `explanation_status: "pending"`.
2. A FastAPI background task sends the computed analysis (numbers, factors, alerts; never the
   photo or account details) to an OpenAI-compatible API (OpenRouter).
3. Models are tried in order from `LLM_MODEL`. A model that returns 404 is skipped for an hour; one
   that is rate-limited (429/402) is skipped for `LLM_COOLDOWN_SECONDS`.
4. On success the explanation is stored with `source: "ai"` and the model name. On failure the
   rule-based text stays. The client polls the scan every 2.5 s while it is pending.

The LLM only rewords facts the engine already computed; it never sets scores or detects
allergens.

### Auth (`services/auth.py`)

- Passwords are hashed with Argon2id.
- Access tokens: 15-minute HS256 JWTs, held only in memory by the client.
- Refresh tokens: random opaque values, stored hashed, sent as an `httpOnly`, `Secure`,
  `SameSite=Lax` cookie scoped to `/api/v1/auth`. Every refresh rotates them.
- Reusing an already-rotated token revokes the whole token family (theft detection). A 30 s
  grace window answers `session_rotated` instead, for the harmless case of two tabs refreshing
  at once.
- The client serializes refreshes across tabs with the Web Locks API and refreshes shortly
  before expiry.

### Limits and quotas

- Monthly scan quotas per plan are counted from `usage_events`. Deleting a scan does not refund
  quota.
- An in-memory sliding-window rate limiter (per IP and per user) protects auth, scanning and the
  public demo. The real client IP comes from `X-Forwarded-For` using `FORWARDED_PROXY_HOPS`.
- Server OCR (fallback) runs in a worker thread behind a concurrency limiter
  (`OCR_MAX_CONCURRENCY`), single-threaded (`OMP_THREAD_LIMIT=1`), within one time budget.

### Data model

| Table | Purpose |
| --- | --- |
| `users` | Account, plan, preferences (default goal, diet, allergens), Stripe customer |
| `scans` | Title, source, extracted text, full analysis report (JSON), explanation and status, favourite |
| `usage_events` | One row per counted scan, for quotas and stats |
| `refresh_tokens` | Hashed refresh tokens with family, expiry and revocation |
| `password_reset_tokens` | Hashed single-use reset tokens |

## Frontend (`frontend/src`)

- **Routing:** React Router with lazy-loaded pages. `/app/*` is guarded by `RequireAuth`.
- **Server state:** TanStack Query. Scans, stats, usage and subscription are cached and
  invalidated on mutation; goal switching and favourites update optimistically.
- **API client (`lib/api.ts`):**
  - Attaches the access token and refreshes once on a 401, then retries the request.
  - Retries GET requests while the free Render instance wakes up, driving the "waking up"
    banner.
- **Forms:** react-hook-form and zod. Image uploads are downscaled in the browser (≤ 2400 px
  JPEG) before upload.

## Running on free tiers

| Constraint | How it's handled |
| --- | --- |
| Render free sleeps after ~15 min idle | Client retries with a "waking up" banner; the landing page pings `/health` early |
| 512 MB RAM, ~0.1 CPU | OCR runs in the browser; the server only parses text (~200 ms per scan) |
| No persistent disk on Render free | Postgres on Neon; nothing is written to local disk |
| Free LLMs come and go, and rate-limit | Fallback chain with cooldowns; rule-based text when all fail |
| Free Postgres connection caps | Pool of 5 (+5 overflow), pre-ping, PgBouncer-safe settings for pooled URLs |

## Scaling later (not needed on the free tier)

The boundaries above are where to cut when traffic grows:

1. **More API instances:** move the rate limiter and LLM cooldowns from memory to Redis (or
   Postgres). The rest of the API is stateless.
2. **Background work:** move the LLM call (and fallback OCR) behind a queue (e.g. a
   Postgres-backed job table or Redis). Scans already have an async status, so the client needs
   no changes.
3. **Better OCR on hard photos:** swap the OCR integration for a cloud vision API behind the same
   function.
4. **Product database:** look up barcodes (e.g. Open Food Facts) before OCR and cache results.
