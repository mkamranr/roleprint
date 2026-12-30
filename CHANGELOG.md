# Changelog

All notable changes are listed here. Versions follow [Semantic Versioning](https://semver.org/). The release procedure is in [docs/operations.md](docs/operations.md#6-release-procedure).

## [Unreleased]

## [0.3.0] - 2026-12-30

### Upgrade notes
- Run `alembic upgrade head` after updating: migrations `0007` (AI provider reasoning setting) and `0008` (job-match answers, skill aliases, job posting links) are required.

### Added
- Ten new draft Country Lens packs: Qatar, Kuwait, Bahrain, Oman, France, Ireland, Spain, Italy, Switzerland and Sweden.
- Applications now open on a tracker board with one column per stage (the table is still there under "List"; the choice is remembered). Drag a card to another column to change its stage, or use the card's "Move to" menu, which works by keyboard, on touch screens and with screen readers. Moving a card into Applied without a date asks for the date applied, with today filled in. Only the stage (and that date) changes, and the move is recorded in the status history. If a move fails, the card goes back and an error explains why.
- AI providers have a **Reasoning / thinking** setting (Automatic, Off, Low, Medium, High; `AI_REASONING` for the installation default). The output limit leaves room for thinking, Claude gets `thinking`/effort, OpenAI reasoning models (o-series, GPT-5) get `max_completion_tokens` and no temperature, and OpenRouter gets its own `reasoning` object. Migration `0007` adds the column.
- Job Match asks **“Do you have this experience?”** for each skill, tool, language or soft skill the job names that your Career DNA doesn't show yet (up to 15, required first), plus optional “make it stronger” questions for skills that are only in your Skills list. Answer yes, no or skip, say which role or project it was in and, if you like, what you did. A “yes” can be **saved to Career DNA** (the skill with its evidence link, the tool on the role, and an achievement line styled like the role's other bullets; languages go to Languages with your level) or used **for tailored resumes for this job only**, leaving Career DNA untouched. “No” answers are remembered. You can also add something the job asks for that wasn't recognised. Only your own roles and projects can be chosen. Migration `0008` adds the columns.
- **Write it with AI** (optional) drafts the achievement line for an answer from your Career DNA and what you wrote. Drafts that add numbers, tools or skills you haven't given are removed, not just flagged, and nothing is saved until you save the answer.
- Tailored resumes remember their job: the creation message, a live **Job match** badge in the editor (updated on every save) and the Quality Lab show how much of the job *this version* covers, next to the whole Career DNA's coverage. Refreshing a tailored resume from Career DNA, or duplicating it, keeps its resume-only answers. Achievement lines that came from answers stay last in their role when bullets are ordered by relevance, and new lines follow the role's ending punctuation.
- Better job-ad vocabulary: many AI-platform, cloud, data and IT tools, spoken languages and common soft skills are recognised; ambiguous words (“Polish”, “Workday”) only count when written as names. Skills have an **Also known as** field, so your own names for a skill are matched too, and tools listed on your roles and projects are recognised in job ads.
- Removing things: **Remove several** for skills and languages (only your own entries are touched), and a **Delete** button when editing any Career DNA entry. Deleting a job analysis keeps the tailored resumes and applications made from it.
- A job analysis can store the **link to the job posting** (http/https only); it is shown on the analysis and on the application, and opens with `rel="noopener noreferrer nofollow"`.

### Changed
- PDF and Word exports: long entries (four or more bullets) can now continue on the next page between bullets instead of jumping whole to the next page and leaving a large gap. The heading stays with the first bullet, a bullet is never split, the tools and link lines stay with the last bullet, and short entries are kept whole.
- Word exports use the same fonts as the PDF (Arial / Times New Roman, metric-compatible with the Liberation fonts in the image) and the same accent rule under the header. The live preview's serif face now matches the exports too.
- AI requests adapt to what each endpoint accepts: when a provider rejects a parameter (HTTP 400), the request is repeated without it (temperature, reasoning level, `max_tokens` / `max_completion_tokens`, a too-large output limit, JSON schema then JSON mode then prompt-only JSON; for Anthropic disabled thinking, effort or temperature). Replies wrapped in `<think>` blocks, code fences or prose are now read correctly.
- Clearer AI errors: a timeout (with advice to lower Reasoning, pick a faster model or raise the timeout) is told apart from a network/DNS failure; 404 says the model or endpoint was not found; replies cut short while thinking and provider refusals are explained.
- The provider **Test** now shows the model, response time, a reply excerpt, whether the model reasoned (and how many tokens), token usage, any adjustments made, a tip for slow or reasoning models, and a note when the provider is not enabled.
- When AI can't be used, the app says exactly why: off for the installation (`AI_ENABLED=false`), switched off by an administrator, not turned on in Settings, a shared provider saved but not enabled, or no provider yet. Administrators also see this note where AI buttons are hidden.
- The README is a short overview; features, deployment and development details are in `docs/features.md`, `docs/deployment.md` and `docs/development.md`.

### Fixed
- `python -m app.cli backup` no longer overwrites an earlier backup made in the same second; the new file gets a `-2`, `-3`… suffix.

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
