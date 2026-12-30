# Deploying Roleprint with Docker

This guide covers Docker Desktop (Windows/macOS) and Linux servers. Commands are shown for
**bash** and **PowerShell** where the syntax differs.

## 1. Prerequisites

- Docker Desktop with Compose, or Docker Engine + the Compose plugin (`docker compose version`).
- About 2 GB RAM free for the core stack.
- For internet-facing servers: a DNS name and TLS certificate (terminate TLS at Nginx or an upstream proxy/load balancer).

## 2. Configure

```bash
cp .env.example .env
```

```powershell
Copy-Item .env.example .env
```

Generate three different random values and paste them into `.env` as `APP_SECRET_KEY`, `APP_ENCRYPTION_KEY` and `DB_PASSWORD`. Hex output keeps special characters out of the database password:

```bash
openssl rand -hex 32
# or
python3 -c "import secrets; print(secrets.token_hex(32))"
```

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Keep a safe copy of `APP_ENCRYPTION_KEY`: it decrypts stored AI provider keys, and a backup can only be restored with the same value.

Also review:

| Variable | Notes |
| --- | --- |
| `PUBLIC_BASE_URL` | URL users open, used in emails, e.g. `https://roleprint.example.com` |
| `HTTP_PORT` | Host port for Nginx (default `8080`) |
| `COOKIE_SECURE` | `true` when served over HTTPS (required in real deployments) |
| `SMTP_*` | Needed for verification and password-reset emails. If unset, links are only logged |
| `QUEUE_ENABLED` | Keep `false` for the core profile |

The API validates configuration at startup and exits with a clear message if production secrets are still placeholders.

## 3. Start the core stack

```bash
docker compose up -d --build
docker compose ps
```

Services: `proxy` (Nginx, published on `HTTP_PORT`), `api` (FastAPI) and `db` (PostgreSQL 16). Database ports are **not** published.

To use the prebuilt images from GitHub Container Registry instead of building locally, run `docker compose pull api proxy && docker compose up -d`. `ROLEPRINT_VERSION` in `.env` selects the release.

## 4. Run database migrations

Run migrations as a one-off step on every install and upgrade:

```bash
docker compose exec api alembic upgrade head
```

## 5. Create the first administrator

```bash
docker compose exec api python -m app.cli create-admin --email admin@example.com
```

You will be prompted for a password (minimum 10 characters). Running the command for an existing user promotes them to admin.

Optional demo account with synthetic data (do not use on public servers):

```bash
docker compose exec api python -m app.cli seed-demo
```

## 6. Verify

```bash
curl -fsS http://localhost:8080/health/live
curl -fsS http://localhost:8080/health/ready
```

```powershell
Invoke-RestMethod http://localhost:8080/health/ready
```

`/health/ready` checks the database, the migration state and storage. Then open `http://localhost:8080`, register, build a profile, create a resume and export it as PDF and DOCX.

### Optional settings

| Setting | How |
| --- | --- |
| AI | Set `AI_ENABLED=true`, run `docker compose up -d`, then add providers in **Admin Console → AI configuration**. For a model on the Docker host, use `http://host.docker.internal:11434/v1` (Ollama). See [ai.md](ai.md) |
| Email | Fill in `SMTP_*`. Without it, verification and reset links are only written to `docker compose logs api` |
| Metrics | Set `METRICS_TOKEN` to enable the Prometheus `/metrics` endpoint |

### Everyday commands

```bash
docker compose logs -f api                              # API logs
docker compose exec api python -m app.cli backup        # backup to /app/data/backups/
docker compose cp api:/app/data/backups/<file> ./       # copy a backup off the server
docker compose down                                     # stop (data is kept)
```

## 7. Optional: background worker (`full` profile)

```bash
# set QUEUE_ENABLED=true in .env first
docker compose --profile full up -d --build
```

Iteration 1 runs all work synchronously, so the worker is idle until queued job types ship.

## 8. Development overrides

To publish the API (8000) and database (5432) on loopback and enable hot reload:

```bash
cp docker-compose.override.example.yml docker-compose.override.yml
docker compose up -d --build
```

```powershell
Copy-Item docker-compose.override.example.yml docker-compose.override.yml
docker compose up -d --build
```

Never use the override file on production hosts.

## 9. Linux server checklist

1. Create a dedicated non-root operator account and deployment directory, e.g. `/opt/roleprint`.
2. Clone the repository and configure `.env` as above, with `COOKIE_SECURE=true` and an HTTPS `PUBLIC_BASE_URL`.
3. Terminate TLS: either put a TLS reverse proxy (Caddy, Traefik, a cloud load balancer) in front of `HTTP_PORT`, or add a TLS server block to `deploy/nginx/default.conf` and mount the certificates.
4. Restrict the firewall to 80/443 (and SSH), for example `ufw allow 80,443/tcp`.
5. Run `docker compose up -d --build`, then apply migrations.
6. Schedule backups (below).

## 10. Backups

Back up the database and the private file volume together. The built-in portable backup does both in one verified archive:

```bash
docker compose exec api python -m app.cli backup        # → /app/data/backups/roleprint-<timestamp>.tar.gz
```

Scheduling, off-host copies, restore steps and restore drills are in the [operations runbook](operations.md#2-backups). The engine-native alternative:

```bash
mkdir -p backups
docker compose exec -T db pg_dump -U roleprint -d roleprint -Fc > backups/roleprint-$(date +%F).dump
docker run --rm -v roleprint_roleprint_data:/data -v "$PWD/backups":/backup alpine \
  tar czf /backup/files-$(date +%F).tgz -C /data uploads exports
```

```powershell
New-Item -ItemType Directory -Force backups | Out-Null
$d = Get-Date -Format yyyy-MM-dd
docker compose exec -T db pg_dump -U roleprint -d roleprint -Fc > "backups/roleprint-$d.dump"
docker run --rm -v roleprint_roleprint_data:/data -v "${PWD}/backups:/backup" alpine tar czf "/backup/files-$d.tgz" -C /data uploads exports
```

> PowerShell 5's `>` redirection can corrupt binary output. On Windows, prefer running the `pg_dump` line from Git Bash or WSL, or use PowerShell 7+.

Restore the database:

```bash
docker compose exec -T db pg_restore -U roleprint -d roleprint --clean --if-exists < backups/roleprint-YYYY-MM-DD.dump
```

Store `APP_ENCRYPTION_KEY` separately from backups, and test restores regularly.

## 11. Upgrades and rollback

1. Back up the database and files (section 10).
2. `git pull`, or extract the new release, and bump `ROLEPRINT_VERSION` in `.env`.
3. `docker compose up -d --build`
4. `docker compose exec api alembic upgrade head`
5. Verify `/health/ready`.

To roll back the application, set `ROLEPRINT_VERSION` to the previous tag and run `docker compose up -d`. Every migration has a tested `downgrade`, but downgrades that drop columns lose the data written to them. The full release, upgrade and rollback procedure (application-only, application + schema, and restore) is in the [operations runbook](operations.md#6-release-procedure).

## 12. Troubleshooting

| Symptom | Check |
| --- | --- |
| `api` keeps restarting | `docker compose logs api`. Usually placeholder secrets or a wrong `DB_PASSWORD` |
| `/health/ready` reports a migration problem | Run `docker compose exec api alembic upgrade head` |
| Login works but the session is lost | `COOKIE_SECURE=true` while serving plain HTTP |
| No emails | Configure `SMTP_*`. Until then, links appear in `docker compose logs api` |
| Database login fails after changing `DB_PASSWORD` | PostgreSQL keeps the password from its first start. Restore the original value, or reset with `docker compose down -v` (**deletes all data**) |
| Port already in use | Change `HTTP_PORT` in `.env` |
