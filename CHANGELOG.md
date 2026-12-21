# Changelog

All notable changes are listed here. Versions follow [Semantic Versioning](https://semver.org/). The release procedure is in [docs/operations.md](docs/operations.md#6-release-procedure).

## [Unreleased]

## [0.2.0] - 2026-12-21

### Added
- Launch hardening:
  - automated tenant-isolation sweep across every ID-bearing API route;
  - security-header and CSRF tests;
  - a test proving every core journey works with AI switched off.
- Portable backup and restore: `python -m app.cli backup | verify-backup | restore`. Archives are checksummed, engine-independent and restored in one transaction. Includes a documented restore drill.
- Monitoring:
  - token-protected Prometheus `/metrics`, labelled by route template;
  - anonymous, aggregate-only product analytics (`ANALYTICS_ENABLED`);
  - an Admin Console "Product usage" panel.
- Privacy policy, terms and help pages (`/privacy`, `/terms`, `/help`), linked from the landing page, sign-up and the app menu.
- CI:
  - backend tests on Python 3.12 and 3.10;
  - migration upgrade, drift check, downgrade and upgrade;
  - `pip-audit`;
  - frontend build and `npm audit`;
  - Docker image builds with a Trivy vulnerability scan.
- Release workflow: version tags publish multi-architecture (amd64 and arm64) Docker images to GitHub Container Registry (`ghcr.io/mkamranr/roleprint-api`, `ghcr.io/mkamranr/roleprint-proxy`) and create the GitHub release.
- Load-test script and document-size tests. Browser accessibility (axe-core) and cross-browser and mobile smoke checks in `e2e/`.
- Operations runbook: backups, restore, monitoring and alerts, capacity, release, upgrade, rollback and incidents.

### Changed
- Muted text colour darkened so all secondary text meets WCAG AA contrast. The resume preview is now keyboard-scrollable.
- Mobile layout fixes: no sideways scrolling on the dashboard or the applications list.
- The API worker count is set by `WEB_CONCURRENCY` (default 2).
- `backup` writes to `<STORAGE_ROOT>/backups` by default.
- Docker Compose now uses the published GHCR image names, so `docker compose pull` works without building locally. Base images follow patched tags (`python:3.12-slim-bookworm`, `nginx-unprivileged:alpine-slim` with Alpine security updates applied, `postgres:16-alpine`, `redis:7-alpine`).
- Minimum versions for transitive dependencies with known vulnerabilities (Pillow and dnspython) on Python 3.11 and later.

## [0.1.0]

First release of the MVP and its extensions:
- Career DNA profile;
- resume editor with version history;
- 8 templates;
- verified PDF and DOCX export;
- resume import;
- Job Match Studio and Country Lens;
- Quality Lab;
- cover letters and Application Packs;
- optional, consent-based AI assistance with OpenAI-compatible (including local) and Anthropic providers;
- Docker Compose deployment.
