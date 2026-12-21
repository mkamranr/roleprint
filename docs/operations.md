# Operations runbook

This runbook covers day-2 operations for a Docker Compose deployment: backups and restore drills, monitoring, releases, upgrades and rollback, and incident response. First-time installation is in [deployment.md](deployment.md).

Commands assume the repository root and the default Compose project name (`roleprint`).

---

## 1. What has to be protected

| Asset | Where | Notes |
| --- | --- | --- |
| Database | `db` service (PostgreSQL), volume `roleprint_postgres_data` | All accounts, profiles, resumes, versions, applications, audit log |
| Private files | volume `roleprint_roleprint_data` → `/app/data/{uploads,exports}` | Uploaded resumes and generated PDF/DOCX |
| `APP_SECRET_KEY` | `.env` | Session signing. Losing it signs everyone out, but loses no data |
| `APP_ENCRYPTION_KEY` | `.env` | Decrypts stored AI provider keys. **Without it, those keys can't be recovered** (re-enter them). Store it in a password manager or secret store, **separately from backups** |

A backup is only useful if the database and files come from the same moment. Both methods below capture them together.

## 2. Backups

### 2.1 Portable backup (recommended baseline)

The built-in CLI writes one `.tar.gz` file containing:
- every table as JSON lines;
- the private files;
- a manifest with the schema revision, row counts and a SHA-256 checksum for every member.

The archive is engine-independent: it can be restored into PostgreSQL or SQLite.

```bash
# Inside the running API container; written to the data volume (/app/data/backups, never itself backed up)
docker compose exec api python -m app.cli backup
# → Backup written to /app/data/backups/roleprint-20261221-063915.tar.gz (schema 0006, 248 rows, 20 files).

# Copy it off the host (do this every time: a backup on the same disk is not a backup)
docker compose cp api:/app/data/backups/roleprint-20261221-063915.tar.gz ./backups/

# Check integrity at any time (manifest, member set, every checksum)
docker compose exec api python -m app.cli verify-backup /app/data/backups/roleprint-20261221-063915.tar.gz
```

Local development (SQLite):

```bash
cd backend && python -m app.cli backup --out ../backups/dev.tar.gz
```

The archive contains personal data. Encrypt it at rest (for example `age`, `gpg`, or an encrypted bucket) and restrict who can read it.

### 2.2 PostgreSQL native dump (complement for large installations)

`pg_dump` is faster for large databases and supports point-in-time tooling. Pair it with a copy of the file volume taken at the same time:

```bash
docker compose exec -T db pg_dump -U roleprint -d roleprint -Fc > backups/roleprint-$(date +%F).dump
docker run --rm -v roleprint_roleprint_data:/data -v "$PWD/backups":/backup alpine \
  tar czf /backup/files-$(date +%F).tgz -C /data uploads exports
```

### 2.3 Schedule and retention

Suggested schedule for a small installation (host cron or a systemd timer):

```cron
# 02:15 daily: portable backup, copy off-host, keep 14 daily + 8 weekly
15 2 * * * cd /opt/roleprint && docker compose exec -T api python -m app.cli backup && \
           docker compose cp api:/app/data/backups/. /srv/backups/roleprint/ && \
           docker compose exec -T api sh -c 'find /app/data/backups -name "*.tar.gz" -mtime +2 -delete'
```

Ship `/srv/backups/roleprint/` to off-site storage, and prune it by your retention policy. Deleted accounts disappear from backups once those backups age out. The privacy policy states this.

## 3. Restore

`restore` verifies the whole archive before changing anything:
- the format;
- path safety (no absolute paths or `..`);
- every checksum;
- that the schema revision matches the database.

It then replaces all rows in **one transaction** and writes the files. It refuses to run on a database that already has users unless you pass `--force`.

### 3.1 Restore into a fresh installation (disaster recovery)

```bash
# 1. Bring up a fresh stack with the SAME release as the backup (manifest "app_version"),
#    and the same APP_ENCRYPTION_KEY.
docker compose up -d db api
# 2. Create the schema at the backup's revision (manifest "schema_revision", e.g. 0006)
docker compose exec api alembic upgrade 0006
# 3. Copy the archive in and restore it
docker compose cp ./backups/roleprint-20261221-063915.tar.gz api:/app/data/backups/
docker compose exec api python -m app.cli restore /app/data/backups/roleprint-20261221-063915.tar.gz
# 4. Bring the schema up to the current release, then start everything
docker compose exec api alembic upgrade head
docker compose up -d
```

### 3.2 Roll the current installation back to a backup

Use this only when you have decided to lose all changes made since the backup:

```bash
docker compose stop proxy                                   # stop user traffic
docker compose exec api python -m app.cli backup            # safety copy of the current state
docker compose exec api alembic downgrade <backup revision> # only if the schema moved on since the backup
docker compose exec api python -m app.cli restore /app/data/backups/<archive>.tar.gz --force
docker compose exec api alembic upgrade head
docker compose start proxy
```

### 3.3 From a `pg_dump`

```bash
docker compose exec -T db pg_restore -U roleprint -d roleprint --clean --if-exists < backups/roleprint-YYYY-MM-DD.dump
docker run --rm -v roleprint_roleprint_data:/data -v "$PWD/backups":/backup alpine \
  sh -c 'rm -rf /data/uploads /data/exports && tar xzf /backup/files-YYYY-MM-DD.tgz -C /data'
```

### 3.4 Restore drill (do it quarterly, and before every major upgrade)

An untested backup is a hope. The drill:

1. Take a fresh backup and run `verify-backup`.
2. Restore it into a **throwaway** database. Locally, use a temporary SQLite file:
   ```bash
   cd backend
   DATABASE_URL=sqlite:///./drill.db STORAGE_ROOT=./drill-data alembic upgrade <revision>
   DATABASE_URL=sqlite:///./drill.db STORAGE_ROOT=./drill-data python -m app.cli restore <archive>
   ```
3. Check that the row counts match the manifest. Sign in as a known account, open a resume and download an export.
4. Record the date, archive name, duration and result.

**Last drill:** 2026-12-21, development dataset, following steps 1–3 above exactly.
- Backup: schema 0006, 248 rows and 20 files. `verify-backup` passed.
- Restored into a fresh SQLite database migrated to 0006, in about 20 s end to end.
- All 29 tables' row counts matched the source, and all 20 files were restored.
- A second restore without `--force` was refused, as expected.

The round trip and the corruption, traversal and wrong-format rejections also run in CI (`backend/tests/test_backup.py`).

## 4. Monitoring

### 4.1 Health endpoints

| Endpoint | Meaning | Use |
| --- | --- | --- |
| `GET /health/live` | The process is up | Container healthcheck, restart policy |
| `GET /health/ready` | Database reachable, migrations applied, storage writable. Returns 503 with `checks` otherwise | Load balancer readiness, uptime monitor |
| `/nginx-health` | Proxy is up | Edge monitor |

Point an external uptime monitor at `https://<your-host>/health/ready` every minute. Alert after 3 consecutive failures.

### 4.2 Metrics (Prometheus)

Set `METRICS_TOKEN` in `.env` to enable `GET /metrics` on the API. Without a token the endpoint returns 404. It is **not** routed by the proxy, so scrape it from inside the Docker network:

```yaml
# prometheus.yml (Prometheus attached to the roleprint network)
scrape_configs:
  - job_name: roleprint
    metrics_path: /metrics
    authorization: { type: Bearer, credentials: "<METRICS_TOKEN>" }
    static_configs: [{ targets: ["api:8000"] }]
```

Exposed series:
- `roleprint_up`;
- `roleprint_process_start_time_seconds`;
- `roleprint_http_requests_total{method,route,status}`, where `route` is the template (e.g. `/api/v1/resumes/{resume_id}`) and `status` is the class (`2xx`, `4xx`, `5xx`);
- `roleprint_http_request_duration_seconds` (histogram).

Labels never contain IDs or user data.

Counters live in process memory. With `WEB_CONCURRENCY>1`, each scrape reads one worker. For exact numbers, set `WEB_CONCURRENCY=1` and scale by running more `api` containers.

Suggested alerts:

| Alert | Expression (PromQL) | For |
| --- | --- | --- |
| Error rate | `sum(rate(roleprint_http_requests_total{status="5xx"}[5m])) / sum(rate(roleprint_http_requests_total[5m])) > 0.02` | 10m |
| Slow API | `histogram_quantile(0.95, sum by (le) (rate(roleprint_http_request_duration_seconds_bucket{route!~".*/export.*"}[5m]))) > 1` | 15m |
| Slow exports | `histogram_quantile(0.95, sum by (le) (rate(roleprint_http_request_duration_seconds_bucket{route=~".*/export"}[5m]))) > 5` | 15m |
| Login abuse | `sum(rate(roleprint_http_requests_total{route="/api/v1/auth/login",status="4xx"}[5m])) > 2` | 10m |
| Not ready | Uptime monitor on `/health/ready` | 3 checks |

Also watch host disk usage on both volumes (alert at 80%), and PostgreSQL connections.

### 4.3 Logs

The API writes one JSON line per request in production (`APP_ENV=production`). Each line has `request_id`, `method`, `path`, `status` and `duration_ms`. **Request bodies, query strings and cookies are never logged.** Every response carries `X-Request-ID`, so ask users for it when they report a problem.

```bash
docker compose logs -f --since 1h api
docker compose logs api | grep '"status": 5'        # server errors
```

Configure the Docker log driver's rotation, or ship logs to your aggregator:

```json
{ "log-driver": "json-file", "log-opts": { "max-size": "20m", "max-file": "5" } }
```

### 4.4 Product analytics and the audit trail

- **Admin Console → Product usage** shows anonymous daily feature counts (for example exports and job analyses). They contain no user IDs, IPs or content. Set `ANALYTICS_ENABLED=false` to stop recording. The endpoint is `GET /api/v1/admin/analytics?days=30`.
- **Admin Console → Recent audit events** shows security-relevant actions: sign-ins, exports, account deletion, AI use and admin changes.
- **AI usage** (requests and tokens per action) appears under AI configuration, together with the per-user and global daily quotas.

## 5. Capacity and load-test baseline

Measured on 2026-12-21 against a single development API process (SQLite, one uvicorn worker, Windows laptop). It used `backend/scripts/loadtest.py` with 8 concurrent users for 30 s on a mixed workload: dashboard, profile, resume list and detail, quality checks, plain text, applications, templates and PDF export.

| Request | p50 | p95 |
| --- | --- | --- |
| Resume detail | 51 ms | 91 ms |
| Resume list | 62 ms | 109 ms |
| Plain-text preview | 45 ms | 88 ms |
| Templates | 49 ms | 76 ms |
| Applications | 65 ms | 253 ms |
| Profile | 144 ms | 436 ms |
| Quality checks | 153 ms | 495 ms |
| Dashboard | 183 ms | 493 ms |
| PDF export (render + verify) | 400 ms | 627 ms |

Throughput was **59.9 requests/s with 0 errors** (1,796 requests).

Document-size limits are enforced and tested (`backend/tests/test_load.py`):
- A 40-entry × 10-bullet resume exports to both PDF and DOCX, with read-back validation, in about 6 s in total.
- Oversize collections (more than 100 items) and over-length fields are rejected with 422.
- Uploads are capped by `MAX_UPLOAD_MB` (default 5) and `IMPORT_MAX_PDF_PAGES` (default 10).

PDF export is CPU-bound. Budget about 0.5 CPU-seconds per export. On the default Compose limits (1.5 CPUs and 2 workers) expect roughly 3 exports/s sustained. Scale `api` replicas before raising per-container workers.

Re-run against a staging stack after significant changes:

```bash
python backend/scripts/loadtest.py --base https://staging.example.com --email <test user> --password '<password>' --workers 8 --seconds 60
```

Use a dedicated test account. The script creates and exports resumes.

## 6. Release procedure

Versioning follows SemVer. `APP_VERSION` (backend `config.py`), the `ROLEPRINT_VERSION` image tag and the Git tag must all match.

1. **Prepare.** Update `CHANGELOG.md`. Bump the version in `backend/app/core/config.py`, `backend/pyproject.toml` and `frontend/package.json`.
2. **CI must be green** on the release commit (`.github/workflows/ci.yml`):
   - backend tests on Python 3.12 and 3.10;
   - the migration round trip: `upgrade head`, `alembic check` (no model drift), `downgrade base`, `upgrade head`;
   - `pip-audit --strict`;
   - frontend type-check and build, plus `npm audit` (high and above);
   - image builds plus a **Trivy** scan that fails on fixable HIGH/CRITICAL vulnerabilities.
3. **Staging.**
   - Deploy the release candidate to staging using a restored copy of a recent production backup.
   - Run `alembic upgrade head`.
   - Smoke test: register, import, edit, export PDF and DOCX, run a job match, write a cover letter. If AI is used, run one action against the staging provider.
   - Run the load test.
4. **Tag.** `git tag -a vX.Y.Z -m "Roleprint X.Y.Z" && git push origin vX.Y.Z`. The tag triggers `.github/workflows/release.yml`, which publishes `ghcr.io/mkamranr/roleprint-api` and `ghcr.io/mkamranr/roleprint-proxy` (tags `X.Y.Z`, `X.Y` and `latest`) and creates the GitHub release.
5. **Deploy to production** (section 7).
6. **Announce.** Post the changelog entry, including any action users need to take.

Hotfixes branch from the release tag, bump the patch version, and go through the same CI gates.

## 7. Upgrade

```bash
cd /opt/roleprint
docker compose exec api python -m app.cli backup          # 1. pre-upgrade backup (copy it off-host)
git fetch --tags && git checkout vX.Y.Z                    # 2. new release
sed -i 's/^ROLEPRINT_VERSION=.*/ROLEPRINT_VERSION=X.Y.Z/' .env
docker compose pull api proxy                              # 3. fetch the published images (or: docker compose build)
docker compose up -d                                       # 4. recreate containers
docker compose exec api alembic upgrade head               # 5. migrate
curl -fsS https://<host>/health/ready                      # 6. verify, then smoke test
```

Before step 2, read the release notes for new `.env` settings (compare with `.env.example`). Migrations are written to run online. Any migration that needs downtime is called out in the changelog, and for those you stop `proxy` first.

## 8. Rollback

Decide quickly, and prefer rolling back the application over restoring data.

**A. Application only** (the new release has no migration, or the migration is backward-compatible):

```bash
git checkout vPREVIOUS
sed -i 's/^ROLEPRINT_VERSION=.*/ROLEPRINT_VERSION=PREVIOUS/' .env
docker compose up -d                 # previous images are still tagged locally; add --build if they were pruned
```

**B. Application and schema.** Every migration has a tested `downgrade`; CI runs `downgrade base`. Downgrade **while the new code is still deployed**, then switch code:

```bash
docker compose exec api alembic downgrade <previous head revision>   # e.g. 0005
# then follow A
```

Downgrades that drop columns or tables lose the data written to them since the upgrade.

**C. Restore.** Use this if data was damaged, or a downgrade isn't possible. Follow section 3.2 with the pre-upgrade backup. You lose everything written after that backup, so tell affected users.

After any rollback, record what happened and open an issue before trying again.

## 9. Incident checklist

1. **Assess.** Check `/health/ready`, `docker compose ps`, `docker compose logs --since 30m api db proxy`, the error-rate metric and disk space.
2. **Contain.**
   - **Suspected breach:** rotate `APP_SECRET_KEY` (this signs everyone out), change `DB_PASSWORD`, revoke any AI provider keys, preserve logs, and take a backup for forensics.
   - **Runaway AI cost:** in the Admin Console, switch off AI or lower the quotas. This takes effect immediately.
3. **Recover** using sections 7, 8 and 3.
4. **Notify** affected users and, where required, your data-protection authority within the legal deadline.
5. **Review** within a week: timeline, root cause, actions.

## 10. Routine maintenance

| Frequency | Task |
| --- | --- |
| Daily | Automated backup and off-host copy. Glance at alerts |
| Weekly | Review the audit events and AI usage in the Admin Console. Check disk growth |
| Monthly | Apply base-image and dependency updates (rebuild; CI scans them). Check that backups are being pruned |
| Quarterly | Restore drill (§3.4). Review admin accounts. Rotate `METRICS_TOKEN` and AI provider keys |
| Yearly | Review the privacy policy and terms (`/privacy`, `/terms`), and the country rule `reviewed_on` dates |
