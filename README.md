<p align="center">
  <img src="logo.png" alt="Roleprint" width="120">
</p>

<h1 align="center">Roleprint</h1>

<p align="center"><strong>One career profile. Every resume you need.</strong></p>

<p align="center">
  <a href="https://github.com/mkamranr/roleprint/actions/workflows/ci.yml"><img src="https://github.com/mkamranr/roleprint/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="https://github.com/mkamranr/roleprint/releases/latest"><img src="https://img.shields.io/github/v/release/mkamranr/roleprint?sort=semver" alt="Latest release"></a>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12">
  <img src="https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black" alt="React 19">
  <img src="https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white" alt="Docker Compose">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT"></a>
</p>

Roleprint is a self-hosted career-document platform. You keep one evidence-based **Career DNA** profile and create tailored resumes, cover letters and application packs from it, for different roles and countries. Exports are text-based **PDF** and editable **DOCX** files, each checked after export to confirm its text can be read back.

![Roleprint](Roleprint%20Career%20Platform%20Showcase.png)

## Highlights

- **Career DNA profile** with skills linked to the roles and projects that prove them
- **Resume editor** with eight templates, version history and verified PDF/DOCX export
- **Job Match Studio**: compares a job ad with your profile, asks about gaps, and builds tailored copies without changing your profile
- **Country Lens** conventions for 19 markets, and a **Quality Lab** for content and layout checks
- **Cover letters and an application tracker** with a drag-and-drop board
- **Optional AI** with any OpenAI-compatible endpoint or Anthropic: consent first, nothing applied without approval

See [docs/features.md](docs/features.md) for the full list.

## Quick start

Requires Docker with the Compose plugin.

```bash
git clone https://github.com/mkamranr/roleprint.git && cd roleprint
cp .env.example .env        # set APP_SECRET_KEY, APP_ENCRYPTION_KEY and DB_PASSWORD
docker compose up -d --build
docker compose exec api alembic upgrade head
docker compose exec api python -m app.cli create-admin --email you@example.com
```

Open **http://localhost:8080** and sign in. Configuration, HTTPS, upgrades and troubleshooting are covered in the [deployment guide](docs/deployment.md).

## Tech stack

| Layer | Technology |
| --- | --- |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, ReportLab, python-docx, PyMuPDF |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS v4, TanStack Query |
| Infrastructure | Docker Compose: Nginx, FastAPI, PostgreSQL 16 |

## Documentation

| Guide | Contents |
| --- | --- |
| [Features](docs/features.md) | Everything Roleprint does |
| [Deployment](docs/deployment.md) | Installation, configuration, HTTPS, upgrades, troubleshooting |
| [Operations](docs/operations.md) | Backups and restore, monitoring, releases, rollback |
| [AI configuration](docs/ai.md) | Providers, consent, reasoning models, limits |
| [Development](docs/development.md) | Local setup, tests, migrations |
| [Changelog](CHANGELOG.md) | Release history |

## License

Released under the [MIT License](LICENSE). Copyright © 2026 mkamranr.

Third-party dependencies keep their own licenses. [PyMuPDF](https://pymupdf.readthedocs.io/), used to read PDFs during import and export checks, is available under AGPL-3.0 or a commercial license from Artifex; if you distribute Roleprint or offer it as a network service, make sure your use of PyMuPDF meets one of those licenses.
