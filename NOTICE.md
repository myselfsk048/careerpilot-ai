# Notices, provenance and third-party licenses

## Provenance of this project

CareerPilot AI was written as an **independent, clean-room implementation**. A repository named
*ai-job-search* (MIT License, Copyright (c) 2026 Mads Lorentzen) was inspected as a conceptual reference.

What that repository is: a Claude Code *workflow framework* made of Markdown "skills"/prompts, Python command-line
helpers, LaTeX CV templates and README artwork. It contains no web application, API, database, or ML code.

What this project took from it: **only the high-level idea** that a job search is a repeatable loop of
*evaluate fit → tailor application → track outcome*. No source code, prompts, documents, templates, fonts, images,
mascot, README artwork, naming or file structure were copied or adapted. The stack (FastAPI, React, PostgreSQL,
pgvector), the schema, algorithms, UI, brand and documentation here are original. Because no part of the MIT-licensed
work is included, its license notice is not required to be reproduced; it is acknowledged here as a courtesy.

The original project's name, mascot ("Pip") and artwork are *not* used and are not part of this product.

## Branding assets

The CareerPilot AI name, logo mark (`frontend/public/favicon.svg`, `frontend/src/components/Logo.tsx`), colour system,
compass-dial gauge and all copy were created for this project. **Check that the name "CareerPilot" does not conflict
with an existing trademark in your jurisdiction before commercial use.**

## Sample data

`backend/scripts/seed_sample_jobs.py` generates synthetic postings for fictional companies. Nothing is scraped from
real job boards.

## Third-party software (runtime dependencies)

| Package | License |
|---|---|
| FastAPI, Starlette | MIT |
| Uvicorn | BSD-3-Clause |
| SQLAlchemy, Alembic | MIT |
| psycopg 3 | LGPL-3.0 (used unmodified as a dynamically-linked library) |
| pgvector (Python client + PostgreSQL extension) | MIT / PostgreSQL License |
| Pydantic, pydantic-settings | MIT |
| PyJWT | MIT |
| bcrypt | Apache-2.0 |
| pypdf | BSD-3-Clause |
| python-docx | MIT |
| httpx | BSD-3-Clause |
| NumPy | BSD-3-Clause |
| React, React DOM, React Router | MIT |
| Vite, Vitest, Testing Library | MIT |
| TypeScript | Apache-2.0 |
| Bricolage Grotesque, Instrument Sans, JetBrains Mono (via `@fontsource-variable/*`) | SIL Open Font License 1.1 |
| ReportLab (dev/test only) | BSD-3-Clause |

Each package's full license text is available in its distribution (`node_modules/<pkg>/LICENSE`, `pip show -f <pkg>`).
Verify current licenses when you update versions; this table reflects what was pinned when the project was created.
