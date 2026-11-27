<h1 align="center">CareerPilot AI</h1>
<p align="center"><b>Intelligent job search &amp; career agent.</b><br>
Resume analysis · semantic job search · explainable matching · skill-gap planning · application tracking · a grounded career copilot.</p>

---

## What it does

| Area | Capability |
|---|---|
| **Resume lab** | Upload PDF / DOCX / TXT (or paste). Extracts sections, contact info, skills (≈150-skill taxonomy), estimated years of experience (overlapping date ranges merged), seniority, and produces a 0-100 quality score with prioritised, specific fixes (missing metrics, weak phrases, missing sections…). |
| **Semantic job search** | Queries are embedded and matched with **pgvector** cosine distance (HNSW index), expanded with role knowledge ("backend developer" also searches for its core skills) and re-ranked with keyword evidence. Structured filters: remote, location, salary, seniority, skills. |
| **Explainable matching** | Each job gets a 0-100 score from four weighted components - skills (exact + related-family partial credit), embedding similarity, experience fit, preferences - and the UI shows every component, matched / related / missing skills and notes. |
| **Recommendations** | ANN candidate retrieval on your resume embedding, then full scoring. Already-tracked jobs are excluded. |
| **Skill-gap analysis** | Against a specific job or a target role. Priority blends the role profile with live demand across similar jobs in your database; output is a prerequisite-ordered learning plan with effort estimates and practice projects. |
| **Application tracker** | Drag-and-drop pipeline (Saved → Applied → Screening → Interview → Offer / Rejected / Withdrawn), notes, next action + date, and an automatic status timeline. |
| **Career insights** | Market: most in-demand skills (and which you have), salary ranges by level, remote share. Personal: funnel, interview/offer rates, stale applications, upcoming actions. |
| **Tailoring** | Keyword alignment ("add only if true") and an evidence-based cover-letter draft built **only from sentences in your own resume**. Optional LLM polish. |
| **Copilot (RAG)** | Retrieves from your resume chunks, jobs and tracker notes (pgvector), then answers with citations via an LLM - or, with no LLM configured, in clearly labelled **offline mode** from the same retrieval + analytics. |


## Screenshots

| Flight deck (dark) | Job match breakdown |
|---|---|
| ![Dashboard](docs/screenshots/10-dashboard-dark.png) | ![Job drawer](docs/screenshots/05-job-drawer.png) |
| **Flight plan (tracker)** | **Skill radar** |
| ![Tracker](docs/screenshots/06-tracker.png) | ![Skill radar](docs/screenshots/07-skill-radar.png) |
| **Market pulse** | **Copilot** |
| ![Insights](docs/screenshots/08-insights.png) | ![Copilot](docs/screenshots/09-copilot.png) |

Mobile (390 px): ![Mobile](docs/screenshots/11-mobile-dashboard.png)

## Architecture

```
┌────────────────────────┐   /api/v1 (JSON, httpOnly cookie or Bearer JWT)   ┌───────────────────────────────┐
│ React 18 + TS + Vite   │ ────────────────────────────────────────────────▶ │ FastAPI                       │
│ custom design system   │                                                    │  api/      routers (thin)     │
│ (no UI framework)      │ ◀──────────────────────────────────────────────── │  services/ domain logic       │
└────────────────────────┘                                                    │   resume_analyzer, taxonomy   │
                                                                              │   embeddings, vectors, search │
                                                                              │   matching, skill_gap, rag    │
                                                                              │   llm, tailor, insights       │
                                                                              └──────────────┬────────────────┘
                                                                                             │ SQLAlchemy 2 / Alembic
                                                                              ┌──────────────▼────────────────┐
                                                                              │ PostgreSQL 16 + pgvector      │
                                                                              │  vector(384) + HNSW indexes   │
                                                                              └───────────────────────────────┘
        Optional external providers (off by default):  OpenAI-compatible embeddings · Anthropic / OpenAI-compatible LLM
```

Key design decisions

* **Thin routers, pure services.** All scoring/analysis lives in `backend/app/services` and is unit-tested without HTTP.
* **Vector storage is a column type, not a separate service.** `Vector(384)` on PostgreSQL; the same models fall back to JSON + exact NumPy search on SQLite so the suite can run anywhere. Production target is PostgreSQL.
* **Providers behind small interfaces.** `Embedder` (`local` | `openai`) and `LLMClient` (`anthropic` | `openai`-compatible). With no keys the whole product still works.
* **Explainability over opacity.** Match scores are a transparent weighted sum; nothing is a black box.
* **Untrusted-text hygiene.** Resumes and postings are treated as data: control/zero-width characters stripped, they are delimited and flagged as untrusted in LLM prompts, and rendered as plain text in the UI.

### Data model

`users` · `resumes` (+ `resume_chunks`, both embedded) · `jobs` (shared sample jobs have `owner_id = NULL`; user-added jobs are private) · `applications` (+ `application_events`) · `chat_messages`. See `backend/app/models.py` and `backend/migrations/versions/0001_initial_schema.py`.

## Technology stack

Backend: Python 3.12, FastAPI, SQLAlchemy 2, Alembic, psycopg 3, pgvector, Pydantic 2, PyJWT, bcrypt, pypdf, python-docx, httpx, NumPy.
Frontend: React 18, TypeScript, Vite, React Router, self-hosted variable fonts (Bricolage Grotesque, Instrument Sans, JetBrains Mono), hand-written CSS design tokens with light/dark themes and a mobile tab bar.
Data: PostgreSQL 16 + pgvector 0.6 (HNSW, cosine).
Tests: pytest (65), Vitest + Testing Library (12).

## Setup

### Prerequisites
Python 3.11+ (developed on 3.12), Node.js 20+ (developed on 22), and PostgreSQL with pgvector - easiest via Docker.

### 1. Configure
```bash
cp .env.example .env              # Windows PowerShell: Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"   # paste into SECRET_KEY
```
Edit `.env`: set `SECRET_KEY`, and a database password in both `POSTGRES_PASSWORD` and `DATABASE_URL`.

### 2. Database (choose one)

**A. Docker (recommended - pgvector preinstalled)**
```bash
docker compose up -d db
```

**B. Existing local PostgreSQL 14+**
Install the [pgvector extension](https://github.com/pgvector/pgvector#installation) for your PostgreSQL version, then as a **superuser**:
```sql
CREATE USER careerpilot WITH PASSWORD 'your-password';
CREATE DATABASE careerpilot OWNER careerpilot;
\c careerpilot
CREATE EXTENSION IF NOT EXISTS vector;     -- pgvector is not a "trusted" extension, so a superuser must run this once
```
Match `DATABASE_URL` in `.env`: `postgresql+psycopg://careerpilot:your-password@localhost:5432/careerpilot`.

### 3. Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate         # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head              # creates tables + HNSW indexes
python -m scripts.seed_sample_jobs   # optional: ~60 synthetic jobs so you can explore immediately
uvicorn app.main:app --reload     # http://localhost:8000  (docs: /api/docs, health: /api/health)
```

### 4. Frontend
```bash
cd frontend
npm install
npm run dev                       # http://localhost:5173 (proxies /api to :8000)
```
Open http://localhost:5173, create an account, upload a resume, explore jobs.

### Full stack in Docker
```bash
docker compose up --build         # app on http://localhost:8080
```
Set `CORS_ORIGINS=http://localhost:8080` in `.env` for this mode.

## Environment variables

See [`.env.example`](.env.example) for the full annotated list.

| Variable | Purpose |
|---|---|
| `ENV` | `development` or `production`. Production refuses to start with a weak `SECRET_KEY`. |
| `SECRET_KEY` | JWT signing key (32+ chars in production). |
| `DATABASE_URL` | SQLAlchemy URL, `postgresql+psycopg://…`. |
| `COOKIE_SECURE` | `true` when served over HTTPS. |
| `CORS_ORIGINS` | Comma-separated allowed origins. |
| `EMBEDDING_PROVIDER` / `EMBEDDING_DIM` | `local` (default) or `openai`; vector width (default 384). |
| `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_EMBEDDING_MODEL` | For neural embeddings and/or an OpenAI-compatible LLM (also works for local servers such as Ollama via `OPENAI_BASE_URL`). |
| `LLM_PROVIDER` / `LLM_MODEL` | `none` (default), `anthropic` or `openai`. `LLM_MODEL` must be a model id valid for your provider. |
| `ANTHROPIC_API_KEY` | Required for `LLM_PROVIDER=anthropic`. |

After switching embedding provider: `cd backend && python -m scripts.reindex`. Changing `EMBEDDING_DIM` also needs a new Alembic migration (the pgvector column width is fixed).

## Running the tests

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest -q                                   # SQLite (no setup)
# Against real PostgreSQL + pgvector (database must already have `CREATE EXTENSION vector`):
TEST_DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/careerpilot_test python -m pytest -q
```
**Use a dedicated test database: the suite drops and recreates all tables.**
```bash
cd frontend && npm test && npm run typecheck && npm run build
```

## API overview

Interactive docs at `/api/docs`. Prefix `/api/v1`: `auth/*`, `resumes`, `jobs` (+`/import`, `/{id}/match`, `/{id}/tailor`), `recommendations`, `applications` (+`/{id}/events`), `skills/gap|roles|taxonomy`, `insights`, `assistant/ask|history`. Health: `GET /api/health`.

## Project layout
```
backend/app/{api,services,models.py,schemas.py,security.py,config.py,db.py,main.py}
backend/migrations/      Alembic (0001 creates the vector extension, tables, HNSW indexes)
backend/scripts/         seed_sample_jobs.py, reindex.py
backend/tests/           unit + API tests
frontend/src/{pages,components,lib,styles}
docker-compose.yml · .github/workflows/ci.yml · NOTICE.md · LICENSE
```

## Security notes
bcrypt password hashing; httpOnly + SameSite=Lax session cookie (or Bearer token); per-user data scoping on every query (tested); upload size/type/magic-byte checks; login/registration/assistant rate limits; security headers; no secrets in the repo. See limitations below before exposing publicly.

## Known limitations (read before relying on it)

* **The default embedder is not a neural model.** It is a deterministic feature-hashing embedder enriched with skill/role knowledge. It is good at skills- and role-driven similarity and needs no downloads, but understands language less deeply than e.g. `text-embedding-3-small`. For true semantic embeddings set `EMBEDDING_PROVIDER=openai`.
* **LLM and OpenAI-embedding code paths were verified only against mocked HTTP**, not live provider endpoints (no API keys were available during development). Check `LLM_MODEL` against your provider's docs.
* **Docker files and the GitHub Actions workflow were written but not executed** in the development environment.
* **No live job-board ingestion.** Jobs come from manual entry, CSV/JSON import, or the synthetic seed script. Scraping real boards raises ToS/legal questions and was out of scope.
* Resume parsing is heuristic and English-only; scanned (image) PDFs and heavily multi-column layouts may parse poorly. The skill taxonomy covers ≈150 skills, mostly software/data roles; roles outside that domain will get weaker analysis.
* Salary insights only aggregate postings in USD. Salary parsing understands `$/€/£/₹`, `k`, lakh formats and `LPA`.
* Search ranks a candidate pool of the 300 nearest jobs per query (fine for personal-scale corpora).
* The rate limiter is in-process memory; use a shared store (e.g. Redis) behind multiple workers. No email verification, password reset or MFA.
* UI verified in headless Chromium (desktop + 390 px mobile, light + dark). Not tested in Safari/Firefox, no formal accessibility audit.

## Contributing / licence
MIT - see [LICENSE](LICENSE) (replace `[YOUR NAME]`) and [NOTICE.md](NOTICE.md) for provenance and third-party licences.
