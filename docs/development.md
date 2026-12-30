# Development

## Requirements

Python 3.10 or later and Node.js 20 or later. The backend uses SQLite by default, so no database server is needed.

## Run locally

```bash
# Backend: http://localhost:8000
cd backend
python -m venv .venv && source .venv/bin/activate     # PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
python -m app.cli seed-demo                           # demo@example.com / Roleprint-demo-2026
uvicorn app.main:app --reload --port 8000

# Frontend: http://localhost:5173 (proxies /api to the backend)
cd frontend
npm install
npm run dev
```

To develop against the Docker stack with hot reload instead, see [deployment.md](deployment.md#8-development-overrides).

## Tests and checks

```bash
cd backend
pytest                      # full suite
pytest tests/test_jobmatch.py   # one area

cd frontend
npx tsc --noEmit
npm run build
```

Browser accessibility (axe-core) and cross-browser smoke checks live in [`e2e/`](../e2e/README.md).

## Database migrations

Migrations are in `backend/migrations/versions`. After changing a model:

```bash
alembic revision --autogenerate -m "short description"
alembic upgrade head
alembic check               # must report no new upgrade operations
```

CI runs `upgrade head`, `alembic check`, `downgrade base` and `upgrade head` on every push, so every migration needs a working `downgrade`.

## Project layout

| Path | Contents |
| --- | --- |
| `backend/app/modules/` | One package per feature: router, service, models and schemas |
| `backend/app/core/` | Configuration, database, security, backups, metrics |
| `backend/tests/` | pytest suite, including a tenant-isolation sweep over every ID-bearing route |
| `frontend/src/features/` | React pages and components per feature |
| `deploy/` | Nginx image and configuration |

## Releases

The release procedure (version bump, changelog, tag, published images) is in [operations.md](operations.md#6-release-procedure).
