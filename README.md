# Roleprint

**One career profile. Every resume you need.**

Roleprint is a self-hostable career-document platform. You build a reusable, evidence-first
**Career DNA** profile once, then create targeted resume versions for different roles and countries,
switch between ATS-oriented templates without losing content, and export text-based **PDF** and
editable **DOCX** files that are re-validated after export.

## Features (iteration 1)

| Area | What's included |
| --- | --- |
| Accounts | Register/login with HttpOnly cookie sessions + CSRF protection, email verification, password reset, sign-out-everywhere, onboarding preferences |
| Career DNA | Experience (achievements with metric + evidence notes), education, projects, skills with linked evidence, certifications, languages, awards, publications, volunteering; completeness score; JSON import/export |
| Resumes | Create from profile, autosave with conflict detection, undo/redo, section visibility & ordering, immutable version history, compare & restore, duplicate, archive |
| Templates | 8 launch templates (Meridian, Executive, Modern Classic, Technical, Graduate, Compact, Editorial, Creative) with honest ATS labels |
| Export | Text-based PDF (ReportLab) and DOCX (python-docx) from one semantic document model; post-export text extraction checks name, contact and heading order |
| Tracking | Application tracker linked to resume versions; dashboard |
| Privacy | Ownership checks on every resource, private file storage, audit log with redaction, account data export and permanent deletion |
| Ops | `/health/live`, `/health/ready`, admin diagnostics, Docker Compose stack with Nginx + PostgreSQL |

Job Match Studio, Country Lens, Quality Lab, resume import and optional AI assistance are planned for later iterations.

## Tech stack

- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, Argon2 (pwdlib), python-docx, ReportLab, PyMuPDF
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, TanStack Query, React Router
- **Deployment:** Docker Compose — Nginx (static SPA + reverse proxy), FastAPI, PostgreSQL 16; optional Redis + worker (`full` profile)

## Repository layout

```
backend/            FastAPI app (app/), Alembic migrations, tests, Dockerfile
frontend/           React + Vite single-page app
deploy/nginx/       Nginx image (builds the SPA) and site config
docs/               Deployment guide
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

Open <http://localhost:8080>. Full instructions (PowerShell and bash, backups, upgrades): [docs/deployment.md](docs/deployment.md).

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
pytest
```

```bash
cd frontend
npm run build      # type-check + production build
```

## Security notes

- Never commit `.env`; the API refuses to start in production with placeholder secrets.
- Set `COOKIE_SECURE=true` whenever Roleprint is served over HTTPS.
- PostgreSQL and Redis ports are not published by the Compose stack.
- Back up the `postgres_data` and `roleprint_data` volumes together; keep `APP_ENCRYPTION_KEY` separate from backups.
