# Roleprint

**One career profile. Every resume you need.**

Roleprint is a self-hostable career-document platform. You build a reusable, evidence-first
**Career DNA** profile once, then create targeted resume versions for different roles and countries,
switch between ATS-oriented templates without losing content, and export text-based **PDF** and
editable **DOCX** files that are re-validated after export.

## Features

| Area | What's included |
| --- | --- |
| Accounts | Register/login with HttpOnly cookie sessions + CSRF protection, email verification, password reset, sign-out-everywhere, onboarding preferences |
| Career DNA | Experience (achievements with metric + evidence notes), education, projects, skills with linked evidence, certifications, languages, awards, publications, volunteering; completeness score; JSON import/export |
| Resumes | Create from profile, autosave with conflict detection, undo/redo, section visibility & ordering, immutable version history, compare & restore, duplicate, archive |
| Templates | 8 launch templates (Meridian, Executive, Modern Classic, Technical, Graduate, Compact, Editorial, Creative) with honest ATS labels |
| Export | Text-based PDF (ReportLab) and DOCX (python-docx) from one semantic document model; post-export text extraction checks name, contact and heading order |
| Resume import | DOCX, text-based PDF and TXT upload with content-signature checks, zip-bomb/macro/encrypted-PDF rejection and scanned-PDF detection; conservative parser with per-field confidence; review screen before anything is saved (merge or replace) |
| Job Match Studio | Rule-based job description analysis (required vs preferred, skills with aliases, years, degree, seniority); each requirement mapped to Career DNA evidence as supported / partial / gap; a transparent *content coverage indicator* with its formula shown; recommended achievements; accept/reject tailoring suggestions that create a **new** resume — Career DNA is never changed |
| Country Lens | 9 country packs (US, UK, CA, AE, DE, NL, AU, IN, SA): document label, paper size, spelling, date format, length by career stage, section order, photo and personal-details guidance — each rule with a source and review date |
| Quality Lab | Content, dates, headings, layout risk, repetition, readability, evidence, country conventions and job-keyword checks; on-demand text extraction check and plain-text preview. No "ATS score" is ever claimed |
| Cover letters | Starter drafts built only from confirmed Career DNA facts (every quoted fact listed), `[placeholders]` for what only you can write, export blocked until they're replaced; autosaving editor with live preview; PDF and DOCX export styled to match a resume template |
| Application Pack | One page per application: resume with a pinned immutable version (and a warning if it changed since), cover letters, job description snapshot, match analyses with gaps to prepare for, country conventions, private notes and status history |
| Optional AI | Off by default. OpenAI-compatible endpoints (OpenRouter, OpenAI, Groq, Together, Mistral, DeepSeek, and local Ollama / LM Studio / vLLM / llama.cpp) and Anthropic; shared providers in the Admin Console or users' own; encrypted keys, consent, contact redaction, "what will be sent" preview, strict JSON schemas, factuality flags, approval before anything changes, quotas and audit — see [docs/ai.md](docs/ai.md) |
| Tracking | Application tracker and dashboard |
| Privacy | Ownership checks on every resource (swept automatically across every ID-bearing route in the test suite), private file storage, audit log with redaction, account data export and permanent deletion; privacy policy, terms and help pages (`/privacy`, `/terms`, `/help`); anonymous, aggregate-only product analytics that can be switched off |
| Ops | `/health/live`, `/health/ready`, token-protected Prometheus `/metrics`, JSON request logs with request IDs; Admin Console (system health, AI configuration, product usage, audit trail); portable verified backup/restore CLI; Docker Compose stack with Nginx + PostgreSQL; CI with migration round-trip, dependency audits and image scanning — see [docs/operations.md](docs/operations.md) |
| Quality | Automated WCAG 2.1/2.2 AA checks (axe-core) pass on every page, smoke tests in Chrome, Firefox and WebKit (Safari engine) on desktop and phone viewports (`e2e/`), load-test baseline and document-size limits |

Everything except the optional AI row is deterministic and runs without any AI provider. Planned next:
admin editing of Country Lens packs and background export jobs.

## Tech stack

- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, Argon2 (pwdlib), python-docx, ReportLab, PyMuPDF
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, TanStack Query, React Router
- **Deployment:** Docker Compose — Nginx (static SPA + reverse proxy), FastAPI, PostgreSQL 16; optional Redis + worker (`full` profile)

## Repository layout

```
backend/            FastAPI app (app/), Alembic migrations, tests, Dockerfile
frontend/           React + Vite single-page app
deploy/nginx/       Nginx image (builds the SPA) and site config
docs/               Deployment guide, operations runbook, AI guide
docker-compose.yml  Production-oriented stack
.env.example        Configuration template (placeholders only)
```

## Quick start with Docker

```bash
cp .env.example .env            # then edit secrets (see docs/deployment.md)
docker compose up -d --build
docker compose exec api alembic upgrade head
docker compose exec api python -m app.cli create-admin --email admin@example.com
```

Open <http://localhost:8080>. Full instructions (PowerShell and bash): [docs/deployment.md](docs/deployment.md). Backups, monitoring, releases, upgrades and rollback: [docs/operations.md](docs/operations.md).

## Local development (without Docker)

Requirements: Python 3.10+ and Node.js 20+. The backend uses SQLite under `backend/data/` by default.

**Backend**

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
python -m app.cli seed-demo        # optional demo account
uvicorn app.main:app --reload --port 8000
```

API docs (development only): <http://localhost:8000/api/docs>

**Frontend**

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. Vite proxies `/api` and `/health` to the backend.

Demo login after `seed-demo`: `demo@example.com` / `Roleprint-demo-2026` (synthetic data only).

In development, verification and password-reset links are written to the API log instead of being emailed.

## Tests

```bash
cd backend
pytest             # unit, API, tenant-isolation sweep, backup/restore, load and no-AI journey tests
```

```bash
cd frontend
npm run build      # type-check + production build
```

## Security notes

- Never commit `.env`; the API refuses to start in production with placeholder secrets.
- Set `COOKIE_SECURE=true` whenever Roleprint is served over HTTPS.
- PostgreSQL and Redis ports are not published by the Compose stack.
- Back up the database and files together (`python -m app.cli backup`); keep `APP_ENCRYPTION_KEY` separate from backups.
- `/metrics` is disabled unless `METRICS_TOKEN` is set, and is not routed through the public proxy.
