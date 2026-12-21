<p align="center">
  <img src="logo.png" alt="Roleprint" width="120">
</p>

<h1 align="center">Roleprint</h1>

<p align="center"><strong>One career profile. Every resume you need.</strong></p>

<p align="center">
  <a href="https://github.com/mkamranr/roleprint/actions/workflows/ci.yml"><img src="https://github.com/mkamranr/roleprint/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="https://github.com/mkamranr/roleprint/actions/workflows/release.yml"><img src="https://github.com/mkamranr/roleprint/actions/workflows/release.yml/badge.svg" alt="Release"></a>
  <a href="https://github.com/mkamranr/roleprint/releases/latest"><img src="https://img.shields.io/github/v/release/mkamranr/roleprint?sort=semver" alt="Latest release"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black" alt="React 19">
  <img src="https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white" alt="TypeScript">
  <img src="https://img.shields.io/badge/Tailwind_CSS-v4-06B6D4?logo=tailwindcss&logoColor=white" alt="Tailwind CSS v4">
  <img src="https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white" alt="PostgreSQL 16">
  <img src="https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white" alt="Docker Compose">
  <img src="https://img.shields.io/badge/AI-optional-8A2BE2" alt="AI optional">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT"></a>
</p>

Roleprint is a self-hosted career-document platform. You build one evidence-based **Career DNA** profile. From it you create tailored resumes and cover letters for different roles and countries, then export them as text-based **PDF** and editable **DOCX** files. Every exported file is checked after export to confirm its text can be read back.

![Roleprint](Roleprint%20Career%20Platform%20Showcase.png)

## Features

- **Career DNA profile**: experience, achievements, skills with linked evidence, education, projects, certifications and more. JSON import and export.
- **Resume editor**: autosave, undo and redo, section ordering, version history with compare and restore, 8 templates you can switch between without losing content.
- **Verified export**: PDF and DOCX from one document model. Each file is read back after export to check the text.
- **Resume import**: DOCX, PDF and TXT, with a review screen before anything is saved.
- **Job Match Studio**: compares a job description with your profile and marks each requirement supported, partial or gap. Tailored resumes are created as new copies; your profile is never changed.
- **Country Lens**: conventions for US, UK, CA, AE, DE, NL, AU, IN and SA, each rule with its source.
- **Quality Lab**: content, dates, readability and layout-risk checks, an extraction check and a plain-text preview.
- **Cover letters and Application Packs**: drafts built only from facts in your profile, plus one page per application tracking everything about it.
- **Optional AI**: off by default. Works with OpenAI-compatible endpoints (OpenRouter, OpenAI, Groq, local Ollama or LM Studio, and others) and Anthropic. Requires your consent, redacts contact details, and applies nothing until you approve it.
- **Privacy and operations**: per-user data isolation, data export and account deletion, an Admin Console, health checks, metrics, and a verified backup and restore command.

## Tech stack

| Layer | Technology |
| --- | --- |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, ReportLab, python-docx, PyMuPDF |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS v4, TanStack Query |
| Infrastructure | Docker Compose: Nginx, FastAPI and PostgreSQL 16 |

## Deployment (Docker)

### 1. Prerequisites

- Docker Desktop (Windows/macOS), or Docker Engine with the Compose plugin (Linux). Check with `docker compose version`.
- About 2 GB of free RAM.

```bash
git clone https://github.com/mkamranr/roleprint.git
cd roleprint
```

### 2. Configure

```bash
cp .env.example .env            # PowerShell: Copy-Item .env.example .env
```

Generate three random values. Use hex output so the database password contains no special characters:

```bash
openssl rand -hex 32            # or: python -c "import secrets; print(secrets.token_hex(32))"
```

Edit `.env`:

| Variable | Value |
| --- | --- |
| `APP_SECRET_KEY` | Random value, at least 32 characters |
| `APP_ENCRYPTION_KEY` | A different random value. **Keep a safe copy**: it decrypts stored AI keys |
| `DB_PASSWORD` | A different random value |
| `PUBLIC_BASE_URL` | `http://localhost:8080` locally, or your `https://` domain |
| `HTTP_PORT` | Host port for the app (default `8080`) |
| `COOKIE_SECURE` | `false` for plain HTTP, `true` behind HTTPS |

The API won't start if the secrets are still placeholders.

### 3. Start

```bash
docker compose up -d --build
docker compose exec api alembic upgrade head
docker compose exec api python -m app.cli create-admin --email you@example.com
```

To use the prebuilt images from GitHub Container Registry instead of building, replace the first command with `docker compose pull api proxy && docker compose up -d`. `ROLEPRINT_VERSION` in `.env` selects the release.

`create-admin` prompts for a password of at least 10 characters. For a local trial you can add a demo account with sample data: `docker compose exec api python -m app.cli seed-demo` (`demo@example.com` / `Roleprint-demo-2026`).

### 4. Verify

```bash
curl -fsS http://localhost:8080/health/ready     # PowerShell: Invoke-RestMethod http://localhost:8080/health/ready
```

Then open **http://localhost:8080** and sign in.

### Optional settings

| Setting | How |
| --- | --- |
| AI | Set `AI_ENABLED=true`, run `docker compose up -d`, then add providers in **Admin Console → AI configuration**. To use a model running on the Docker host, use `http://host.docker.internal:11434/v1` (Ollama). See [docs/ai.md](docs/ai.md) |
| Email | Fill in `SMTP_*`. Without it, verification and reset links are only written to `docker compose logs api` |
| Metrics | Set `METRICS_TOKEN` to enable the Prometheus `/metrics` endpoint |

### Everyday commands

```bash
docker compose logs -f api                              # API logs
docker compose exec api python -m app.cli backup        # backup to /app/data/backups/
docker compose cp api:/app/data/backups/<file> ./       # copy a backup off the server
docker compose down                                     # stop (data is kept)
```

**Upgrade:** take a backup, `git pull`, set `ROLEPRINT_VERSION` to the new release, then run `docker compose pull api proxy` (or `docker compose build`), `docker compose up -d` and `docker compose exec api alembic upgrade head`. Releases are listed on the [Releases page](https://github.com/mkamranr/roleprint/releases).

### Troubleshooting

| Symptom | Fix |
| --- | --- |
| `api` keeps restarting | Check `docker compose logs api`. The usual cause is placeholder secrets |
| `/health/ready` returns 503 | Run the migration: `docker compose exec api alembic upgrade head` |
| Signed out right after login | `COOKIE_SECURE=true` while using plain `http://` |
| Database login fails after changing `DB_PASSWORD` | PostgreSQL keeps the password from its first start. Restore the original value, or reset with `docker compose down -v` (**deletes all data**) |
| Port already in use | Change `HTTP_PORT` in `.env` |

For internet-facing servers (TLS, firewall), backups, monitoring and rollback, see [docs/deployment.md](docs/deployment.md) and [docs/operations.md](docs/operations.md).

## Local development

Requirements: Python 3.10+ and Node.js 20+. The backend uses SQLite by default.

```bash
# Backend: http://localhost:8000
cd backend
python -m venv .venv && source .venv/bin/activate     # PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
python -m app.cli seed-demo
uvicorn app.main:app --reload --port 8000

# Frontend: http://localhost:5173
cd frontend
npm install
npm run dev
```

Run the tests with `pytest` in `backend/` and `npm run build` in `frontend/`.

## Documentation

- [Deployment guide](docs/deployment.md)
- [Operations runbook](docs/operations.md): backups, monitoring, upgrades, rollback
- [AI configuration](docs/ai.md)
- [Changelog](CHANGELOG.md)

## License

Roleprint is released under the [MIT License](LICENSE). Copyright © 2026 mkamranr.

Third-party dependencies keep their own licenses. In particular, [PyMuPDF](https://pymupdf.readthedocs.io/), used to read PDFs during import and export checks, is available under AGPL-3.0 or a commercial license from Artifex. If you distribute Roleprint or offer it as a network service, make sure your use of PyMuPDF meets one of those licenses.
