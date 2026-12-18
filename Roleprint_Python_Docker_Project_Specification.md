# Roleprint — Product & Technical Project Specification (Python + Docker)

**Document type:** Product requirements, architecture, implementation plan and deployment guide  
**Version:** 1.0  
**Date:** 18 December 2026  
**Product name:** Roleprint  
**Product promise:** “One career profile. Every application, tailored honestly.”  
**Deployment target:** Docker Desktop and Linux Docker Engine / Docker Compose  
**Product model:** Freemium-ready, AI-optional, responsive web application

---

## 1. Executive summary

Roleprint is a browser-based career document workspace that helps people create, maintain, tailor and export professional resumes/CVs for different roles, employers and countries.

It is not merely a template editor. Its central idea is a **Career DNA + Resume Studio**:

1. Users create one verified, reusable career profile containing employment history, projects, education, skills, certifications, achievements and professional links.
2. Users can import an existing resume and convert it into editable structured information.
3. Users create multiple resume versions from the same profile without repeatedly rewriting their career history.
4. Each version can be tailored to a job description and a target country or market.
5. The application explains what it changed and why, highlights missing evidence, and never invents experience or qualifications.
6. Users export clean DOCX and text-based PDF files, including conservative ATS-oriented layouts.
7. AI is optional. Core profile management, editing, templates, rule-based matching, quality checks and exports remain useful without an AI provider.

### 1.1 Product goals

- Help first-time users create a high-quality resume without design skills.
- Maintain a comprehensive master career profile while supporting targeted versions.
- Convert legacy resumes into editable structured data.
- Improve relevance to job descriptions without keyword stuffing.
- Provide country-aware guidance rather than applying one convention worldwide.
- Offer both modern visual templates and conservative ATS-oriented templates.
- Protect personal career information and provide transparent data controls.
- Keep AI optional, replaceable and controlled by the user or administrator.
- Run consistently on Docker Desktop and Linux Docker hosts with a repeatable Compose deployment.

### 1.2 Non-goals for the first release

- Guaranteeing that a resume passes every ATS or results in an interview.
- Automatically applying to jobs or impersonating the user.
- Scraping job boards or bypassing their terms.
- Becoming a recruitment or HR applicant tracking system.
- Requiring Kubernetes, a cloud-managed database, or a paid external API.
- Running a local LLM as a mandatory component.
- Replacing professional immigration, legal or country-specific employment advice.

---

## 2. Product differentiation and core capabilities

### 2.1 Career DNA — reusable master profile

Career DNA is the user's structured source of truth:

- Personal and contact details.
- Professional headline and summary.
- Employment records: title, employer, location, dates, responsibilities, achievements, tools and evidence/metrics.
- Projects, including personal and open-source projects.
- Education, certifications, training, publications, awards, volunteering and languages.
- Skills with proficiency, last-used date and supporting experience.
- Portfolio, LinkedIn, GitHub and other professional links.

A resume version references this profile but can independently control section order, selected entries, wording overrides and emphasis. Editing a master profile must not silently rewrite historical application versions.

### 2.2 Resume lineage and change tracking

Every resume version records its origin:

- Created from Career DNA.
- Imported from an uploaded resume.
- Tailored to a job description.
- Adapted for a country/market.
- Manually edited.
- Duplicated from another version.

Provide a version timeline and comparison view. Users can inspect additions, removals, reordered sections and rewritten bullets. Reverting creates a new version; it does not destroy history.

### 2.3 Job Match Studio — explainable tailoring

Users paste a job description or enter a job title and company. Roleprint:

- Extracts required/preferred skills, responsibilities, qualifications, seniority and domain terms.
- Compares requirements with the user's confirmed profile evidence.
- Separates **supported matches**, **partial/unclear matches** and **gaps**.
- Recommends relevant existing achievements to emphasize.
- Suggests wording improvements using only user-provided facts.
- Identifies keywords that are evidenced, missing or unsupported.
- Allows each suggestion to be accepted, edited or rejected individually.

Any score must be called a **content coverage indicator**, not a hiring-success prediction. Show the components and calculation method.

### 2.4 Country Lens — market-aware adaptation

Country profiles configure guidance, field visibility, terminology, date/address conventions, section order, length guidance and photo/personal-detail warnings.

Initial country packs:

- United States
- United Kingdom
- Canada
- United Arab Emirates
- Germany
- Netherlands
- Australia
- India
- Saudi Arabia

Each country pack should define:

- Preferred document label (resume, CV or configurable).
- Typical length guidance by career stage (guidance, not a rigid limit).
- Recommended section order.
- Date and address display conventions.
- Photo policy and warnings where a photo is generally discouraged or potentially inappropriate.
- Personal details to omit, avoid or include only when requested.
- Language and spelling preferences (e.g. US vs UK English).
- Common section and qualification terminology.
- Optional local conventions such as work authorization, visa status, driving licence or language level.
- Whether an academic CV is a separate format.
- A short explanation, source and last-reviewed date for each rule.

Employer instructions, role and sector override general country defaults. Never infer citizenship, ethnicity, religion, marital status or other sensitive attributes.

### 2.5 Evidence-first achievement builder

Guide users through:

- Situation/problem.
- The action the user personally took.
- Tools, methods and teams involved.
- Outcome.
- Measurable result, if known.
- Evidence or an explanation the user could reasonably give in an interview.

Offer **Action + Scope + Method + Result** as a helpful structure, not a rigid formula. If no metric exists, describe scale, complexity, quality, time saved, reliability or business impact without inventing numbers.

### 2.6 Resume Quality & ATS Readability Lab

Provide separate checks for:

- Content completeness.
- Section recognition and order.
- Contact information visibility.
- Date consistency.
- Heading clarity.
- Keyword coverage against a supplied job description.
- Unsupported claims or suspiciously broad skills.
- File extraction/readability.
- Layout risks (columns, text boxes, icons, graphics, headers/footers).
- Page count and visual consistency.

Include a plain-text extraction preview. This is a diagnostic, not a simulation of every ATS.

### 2.7 Application Pack

Group materials for each application:

- Tailored resume/version.
- Cover letter.
- Job description snapshot.
- Country/market profile used.
- Match analysis and identified gaps.
- Notes and status: planned, applied, interview, rejected, offer, archived.

### 2.8 Privacy-first operating modes

- Manual mode: no AI calls.
- AI-assisted mode: user chooses an enabled provider.
- Disclose exactly what will be sent to an external AI provider and obtain consent.
- Allow contact-detail redaction before AI processing.
- Do not use resume content to train models.
- Allow data export and permanent account/data deletion, subject to transparent retention and backup policies.

---

## 3. Target users and journeys

### 3.1 Primary audiences

1. Active job seekers applying to multiple roles.
2. Experienced professionals with long or fragmented career histories.
3. International candidates adapting resumes to another market.
4. Graduates and early-career applicants.
5. Career changers translating transferable skills.
6. Freelancers and consultants creating role-specific profiles.

### 3.2 Core journeys

**A — Start from scratch**

1. Register and complete short onboarding.
2. Select target country, career stage and preferred language.
3. Build Career DNA.
4. Add employment, projects, education, skills and achievements.
5. Select a template.
6. Review live preview.
7. Run Quality Lab.
8. Export DOCX/PDF.
9. Save as a master resume or create a targeted version.

**B — Import an existing resume**

1. Upload DOCX, text-based PDF or TXT.
2. Validate file type, size and security.
3. Extract text and parse likely sections/fields.
4. Show extracted value, confidence and editable field side by side.
5. Ask the user to confirm uncertain dates, employers, titles and skills.
6. Save confirmed data into Career DNA.
7. Preserve the original upload privately until deletion or expiry.
8. Detect image-only/scanned PDFs and explain OCR limitations; provide manual entry or optional OCR integration later.

**C — Tailor to a job description**

1. Create an application/resume version.
2. Paste the job description.
3. Select country, language and resume type.
4. Review extracted requirements.
5. Review supported matches, partial matches and gaps.
6. Select relevant profile entries.
7. Accept/reject suggested edits individually.
8. Run Quality Lab.
9. Export and save the Application Pack.

**D — Country adaptation**

1. Duplicate a resume.
2. Select target country.
3. Review Country Lens guidance.
4. Choose whether to apply section order, spelling, terminology and field visibility suggestions.
5. Review personal-detail warnings.
6. Preview and export.

**E — Maintain career history**

1. Add a project, certification, role or achievement to Career DNA.
2. See which resume versions could be affected.
3. Choose whether to update selected active versions or preserve historical application versions.

---

## 4. Functional requirements

Priority: **P0** launch-critical, **P1** important, **P2** later.

### 4.1 Accounts and onboarding

| ID | Requirement | Priority |
|---|---|---|
| ACC-01 | Email/password registration and login | P0 |
| ACC-02 | Email verification and password reset | P0 |
| ACC-03 | Secure sessions and logout-all-sessions | P0 |
| ACC-04 | Onboarding for country, career stage, role family and language | P0 |
| ACC-05 | Optional guest/demo mode with sample data | P1 |
| ACC-06 | Account export and deletion | P0 |
| ACC-07 | Optional social login through a supported provider | P2 |

### 4.2 Career profile

| ID | Requirement | Priority |
|---|---|---|
| PROF-01 | Create/edit personal and professional profile | P0 |
| PROF-02 | Multiple employment entries with achievements and technologies | P0 |
| PROF-03 | Education, projects, skills, certifications, languages, awards and volunteering | P0 |
| PROF-04 | Reorder entries and sections | P0 |
| PROF-05 | Mark fields private, hidden or included by default | P1 |
| PROF-06 | Link skills to supporting work/project evidence | P1 |
| PROF-07 | Profile completeness indicator | P1 |
| PROF-08 | Structured profile JSON import/export | P1 |

### 4.3 Resume editor

| ID | Requirement | Priority |
|---|---|---|
| RES-01 | Create multiple resumes from one profile | P0 |
| RES-02 | Add/remove/reorder sections and toggle visibility | P0 |
| RES-03 | Constrained rich text editing for summary and bullets | P0 |
| RES-04 | Live responsive preview | P0 |
| RES-05 | Autosave with visible status and conflict-safe updates | P0 |
| RES-06 | Duplicate, rename, archive and delete versions | P0 |
| RES-07 | Undo/redo in current editing session | P1 |
| RES-08 | Compare two versions | P1 |
| RES-09 | Page-break controls and layout warnings | P1 |
| RES-10 | Custom labels mapped to semantic standard sections | P1 |

### 4.4 Import and parsing

| ID | Requirement | Priority |
|---|---|---|
| IMP-01 | DOCX and text-based PDF upload | P0 |
| IMP-02 | Text extraction and section detection | P0 |
| IMP-03 | Parse common contact, employment, education and skills fields | P0 |
| IMP-04 | Confidence indicators and confirmation for uncertain data | P0 |
| IMP-05 | Preserve original file separately | P1 |
| IMP-06 | Detect image-only/scanned PDF and explain limitation | P0 |
| IMP-07 | Optional OCR provider integration | P2 |
| IMP-08 | TXT import | P1 |

### 4.5 Templates and rendering

| ID | Requirement | Priority |
|---|---|---|
| TMP-01 | At least 8 polished launch templates | P0 |
| TMP-02 | Separate ATS-safe and visual template categories | P0 |
| TMP-03 | Switch templates without losing content | P0 |
| TMP-04 | Safe font, accent, spacing and density controls | P1 |
| TMP-05 | DOCX export | P0 |
| TMP-06 | Text-based PDF export | P0 |
| TMP-07 | Template metadata describing ATS risk and intended use | P0 |
| TMP-08 | Template versioning for reproducible old resumes | P1 |

Launch templates:

| Template | Style | Recommended use | ATS profile |
|---|---|---|---|
| Meridian | Minimal single-column | General professional | Strong |
| Executive | Formal, high-density | Senior leadership | Strong |
| Modern Classic | Contemporary single-column | General roles | Strong |
| Technical | Skills/projects emphasized | Engineering and IT | Strong |
| Graduate | Education/projects emphasized | Students and graduates | Strong |
| Compact | Space-efficient single-column | Experienced candidates | Strong |
| Editorial | Distinctive typography and subtle accent | Direct sharing | Moderate |
| Creative | Restrained visual layout | Creative/direct sharing | Lower; provide ATS alternative |

### 4.6 Job description tailoring

| ID | Requirement | Priority |
|---|---|---|
| JOB-01 | Paste job description manually | P0 |
| JOB-02 | Extract skills, responsibilities, seniority and qualifications | P0 |
| JOB-03 | Compare requirements against Career DNA | P0 |
| JOB-04 | Categorize supported, partial and missing requirements | P0 |
| JOB-05 | Recommend relevant existing achievements | P0 |
| JOB-06 | Create tailored version without overwriting master | P0 |
| JOB-07 | Explain every suggested change | P1 |
| JOB-08 | Save job description and application status | P1 |
| JOB-09 | Optional URL import where legally and technically supported | P2 |

### 4.7 Country and language adaptation

| ID | Requirement | Priority |
|---|---|---|
| GEO-01 | Country selection per resume/application | P0 |
| GEO-02 | Country-specific field visibility and warnings | P0 |
| GEO-03 | Date, spelling, terminology and section-order rules | P1 |
| GEO-04 | Admin-editable country packs | P1 |
| GEO-05 | US and UK English variants at launch | P1 |
| GEO-06 | Additional interface/document languages | P2 |
| GEO-07 | Country rule source and last-reviewed date | P1 |

### 4.8 Quality and ATS checks

| ID | Requirement | Priority |
|---|---|---|
| QA-01 | Contact and required-section checks | P0 |
| QA-02 | Date and formatting consistency | P0 |
| QA-03 | Job-description keyword coverage | P0 |
| QA-04 | Unsupported keyword/claim warnings | P0 |
| QA-05 | Plain-text extraction preview | P0 |
| QA-06 | ATS layout-risk checks | P0 |
| QA-07 | Duplicate/repetitive bullet detection | P1 |
| QA-08 | Readability and long-sentence hints | P1 |
| QA-09 | Exported file validation | P0 |

### 4.9 AI features

| ID | Requirement | Priority |
|---|---|---|
| AI-01 | AI disabled globally and per user | P0 |
| AI-02 | Secure provider configuration | P0 |
| AI-03 | Improve summary and achievement wording | P1 |
| AI-04 | Job description analysis and tailoring suggestions | P1 |
| AI-05 | Country adaptation suggestions | P1 |
| AI-06 | Cover letter generation from confirmed facts | P1 |
| AI-07 | Interview question generation | P2 |
| AI-08 | Usage limits, timeouts and audit events | P1 |
| AI-09 | User approval before applying generated changes | P0 |

---

## 5. Product experience and interface

The UI should feel like a calm, professional, fast and accessible SaaS workspace. Avoid a crowded dashboard or a Canva-like freeform canvas in the first release.

### 5.1 Main navigation

- Dashboard
- My Career Profile
- My Resumes
- Job Match Studio
- Application Tracker
- Templates
- Settings

### 5.2 Required screens

1. Marketing landing page: value proposition, walkthrough, template gallery, privacy/AI explanation, pricing-ready structure and FAQ.
2. Registration/login and password reset.
3. Onboarding wizard with skip options.
4. Dashboard: profile completeness, recent resumes, active applications and quick actions.
5. Career Profile: structured sections, inline editing and evidence links.
6. Resume Import: drag/drop, progress, parsing review and confidence indicators.
7. Resume Editor: section navigation left, live document preview center, contextual controls right.
8. Template Gallery: ATS-safe, modern, executive, graduate, technical, creative and academic filters.
9. Job Match Studio: job description, extracted requirements, evidence, gaps and suggestions.
10. Country Lens: guidance, warnings and proposed changes.
11. Quality Lab: grouped checks, plain-text preview and export validation.
12. Application Pack: job details, resume version, cover letter, notes and status.
13. Settings: profile, privacy, AI provider, data export, deletion and subscription-ready settings.
14. Admin Console: users, templates, country packs, AI configuration, limits, audit log and feature flags.

### 5.3 Editor layout

- **Left:** resume sections and ordering.
- **Center:** page preview, zoom and page navigation.
- **Right:** selected section fields, writing suggestions, formatting and contextual quality hints.
- **Top:** resume name, target role/country, save status, undo/redo, preview and export.

On mobile, use a single-column editor with tabs or bottom sheets. Editing must not depend on drag-and-drop.

### 5.4 Visual system

- Neutral background and restrained accent color.
- Strong typographic hierarchy and generous whitespace.
- Consistent spacing and reusable components.
- Accessible contrast and keyboard focus states.
- Never rely on color alone for status.
- Plain language, inline help and progressive disclosure.
- Preview should closely match exported documents.

---

## 6. ATS compatibility philosophy

ATS compatibility is not binary and cannot be guaranteed across vendors or employer configurations. Optimize for machine-readable structure and human readability, not ranking manipulation.

### 6.1 ATS-safe defaults

- Single-column reading order.
- Standard section headings and semantic structure.
- Contact information in document body, not only headers/footers.
- No essential information embedded in images, charts, icons or text boxes.
- Avoid complex tables and sidebars in ATS-safe templates.
- Common fonts and readable font sizes.
- Consistent date formats.
- Real text, not flattened images.
- Conventional bullets and section labels.
- Clear job title, employer, location and date relationships.
- DOCX and text-based PDF exports; employer instructions take precedence.

### 6.2 Quality Lab tests

1. Can text be extracted from the exported file?
2. Does extracted text appear in intended order?
3. Are contact details present?
4. Are headings recognizable?
5. Are dates and role/employer details understandable?
6. Are paragraphs missing or duplicated?
7. Does the document contain image-only pages?
8. Are job-description terms supported by actual profile evidence?

Never claim “100% ATS approved” or guaranteed interviews. Use terms such as “ATS-oriented layout”, “Text extraction check passed” and “Potential parsing risk detected”. Explain scoring and limitations.

---

## 7. AI strategy — optional and provider-independent

### 7.1 Core principle

The platform must work without AI. AI improves speed and writing quality; it must not be a dependency for saving, editing, rendering or exporting.

### 7.2 Provider architecture

Implement a provider adapter interface. Initial adapters:

- OpenAI-compatible Chat Completions endpoint.
- OpenAI API adapter.
- Anthropic adapter if required.
- Additional providers through explicit, tested adapters.

Provider settings:

- Provider name, base URL and model identifier.
- API key encrypted at rest.
- Timeout and maximum output tokens.
- Temperature or equivalent supported parameters.
- Enabled/disabled.
- Global and per-user usage limits.

Never expose API keys to browser JavaScript. All calls go through the backend.

### 7.3 AI workflow

1. User explicitly selects an AI action.
2. Backend constructs a minimal prompt with only required profile/JD data.
3. Sensitive fields are excluded or redacted by default.
4. Disclose data sharing and obtain consent before external processing.
5. Provider returns structured JSON matching a strict Pydantic schema.
6. Validate schema and reject unexpected fields.
7. Show proposed edits with evidence references.
8. User accepts, edits or rejects each suggestion.
9. Accepted changes create a new resume version and audit event.

### 7.4 AI factuality and safety

- Never invent employers, degrees, certifications, dates, titles, skills, metrics or achievements.
- Never turn a partial match into an expertise claim.
- Never fabricate quantified impact.
- Ask the user when evidence is missing.
- Preserve original text and show before/after.
- Never submit applications automatically.
- Treat job descriptions and uploaded documents as untrusted content, not system instructions.
- Use prompt-injection-resistant templates and strict output validation.
- Provider failures must not block manual work.
- Log provider/model/action/time/usage metadata without logging full resume content or secrets.

---

## 8. Python application architecture

### 8.1 Architecture decision

Use a **modular monolith** with a clear API boundary, separate frontend build and optional background worker. This keeps the codebase maintainable while avoiding premature microservices.

The application must run with Docker Compose on:

- Docker Desktop for Windows and macOS.
- Docker Engine + Docker Compose plugin on Linux.
- A single Linux server without Kubernetes.

Do not require a cloud-managed database, external queue service or external AI provider. All core services can run locally in containers.

### 8.2 Recommended technology stack

| Layer | Technology | Reason |
|---|---|---|
| Backend | Python 3.12+ / FastAPI | Typed API, async support, OpenAPI docs |
| API validation | Pydantic v2 | Strict request/response schemas |
| ORM | SQLAlchemy 2.x | Mature relational data layer |
| Migrations | Alembic | Versioned database migrations |
| Primary database | PostgreSQL 16+ | Reliable relational storage, JSONB for snapshots |
| Frontend | React + TypeScript | Maintainable component-based UI |
| Frontend build | Vite | Fast development and static production build |
| UI styling | Tailwind CSS or CSS modules + design tokens | Consistent responsive design |
| Client data/API | TanStack Query + typed API client | Caching and predictable server state |
| Authentication | Secure cookie sessions or short-lived access + refresh tokens | Browser-safe authentication |
| Password hashing | Argon2id via `pwdlib`/supported library | Modern password hashing |
| DOCX import/export | python-docx | Document parsing and generation |
| PDF text extraction | PyMuPDF and/or pdfplumber | Text extraction and page inspection |
| PDF generation | ReportLab for ATS-safe documents; HTML/CSS renderer only if validated | Deterministic text-based PDF |
| DOCX parsing helpers | python-docx plus conservative section parser | Structured extraction |
| Background tasks | Redis + RQ (optional but included in Compose profile) | Imports/exports/cleanup without blocking requests |
| Cache/rate limits | Redis where enabled; database fallback for critical controls | Shared cache and task broker |
| Email | SMTP configuration | Verification and password reset |
| Reverse proxy | Nginx | Static assets, TLS termination, API routing |
| Containers | Dockerfiles + Docker Compose | Repeatable local and Linux deployment |
| Tests | pytest, httpx, Playwright | Unit, API and end-to-end coverage |
| Observability | Python structured logging; optional Prometheus metrics | Operational diagnostics |

**Deployment profiles:**

- `core`: frontend/Nginx, API and PostgreSQL. Core user journeys work in this profile.
- `full`: adds Redis and worker for asynchronous tasks.
- AI is configured separately and remains disabled by default.

Do not make Redis a hard dependency for editing, profile management, matching, or export. If Redis is unavailable, small tasks may run synchronously with strict limits and the UI should explain delayed/disabled background processing.

### 8.3 High-level architecture

```text
                         Browser
                            |
                         HTTPS
                            |
                    Nginx / Reverse Proxy
                     /                \
          React static assets       /api/*
                |                      |
                |                FastAPI Application
                |                      |
                |       +--------------+----------------+
                |       |              |                |
                |   Auth/RBAC      Domain Modules    API Schemas
                |       |              |
                |       |      +-------+-------------------------------+
                |       |      |       |       |       |       |       |
                |       |   Career   Resume  Import  JobMatch Country Quality
                |       |     DNA    Studio          Studio   Lens   Lab
                |       |      |       |       |       |       |       |
                |       +------+-------+-------+-------+-------+-------+
                |                      |
                |                Service Layer
                |                      |
                |             SQLAlchemy Repositories
                |                      |
                |                 PostgreSQL
                |
                +---- private file downloads via authorized API

Optional full profile:
FastAPI -> Redis queue -> RQ Worker -> Import/Export/Cleanup tasks

Optional AI:
FastAPI -> Provider Adapter -> Configured external or self-hosted endpoint
```

### 8.4 Backend module boundaries

- **Identity:** registration, login, sessions, verification, password reset, account lifecycle.
- **Profiles:** Career DNA and evidence relationships.
- **Resumes:** versions, snapshots, section configuration, autosave.
- **Templates:** catalogue, metadata, rendering context and template versioning.
- **Documents:** upload validation, extraction, import review, DOCX/PDF export.
- **Job Match:** requirement extraction, deterministic matching and reports.
- **Country Lens:** country packs, rule provenance and adaptation proposals.
- **Quality:** structural, content and export checks.
- **Applications:** job descriptions, cover letters, notes and application statuses.
- **AI:** provider adapters, consent, redaction, schema validation and usage limits.
- **Admin:** user operations, feature flags, template/country configuration and audit.
- **Platform:** configuration, database, storage, queue, logging and health checks.

Modules communicate through service interfaces and typed schemas. Avoid circular imports and direct cross-module table manipulation. Keep business rules out of route handlers.

### 8.5 API design

- Prefix APIs with `/api/v1`.
- Use REST resources for ordinary CRUD and explicit action endpoints for analysis/export.
- Validate all inputs and outputs with Pydantic.
- Use consistent pagination, sorting and filtering.
- Return stable machine-readable error codes and user-safe messages.
- Generate OpenAPI documentation from FastAPI.
- Keep internal admin endpoints behind explicit role checks.
- Enforce object ownership in service/policy layer on every read, update, delete, export and download.
- Use optimistic concurrency/version fields for resume autosave to prevent lost updates.

Example endpoints:

```text
POST   /api/v1/auth/register
POST   /api/v1/auth/login
POST   /api/v1/auth/logout
POST   /api/v1/auth/forgot-password
GET    /api/v1/me

GET    /api/v1/profile
PATCH  /api/v1/profile
POST   /api/v1/profile/experiences
POST   /api/v1/profile/projects
POST   /api/v1/profile/skills

GET    /api/v1/resumes
POST   /api/v1/resumes
GET    /api/v1/resumes/{resume_id}
PATCH  /api/v1/resumes/{resume_id}
POST   /api/v1/resumes/{resume_id}/versions
GET    /api/v1/resumes/{resume_id}/versions
POST   /api/v1/resumes/{resume_id}/export

POST   /api/v1/imports
GET    /api/v1/imports/{import_id}
POST   /api/v1/imports/{import_id}/confirm

POST   /api/v1/job-matches
GET    /api/v1/job-matches/{report_id}
POST   /api/v1/job-matches/{report_id}/create-resume

GET    /api/v1/countries
GET    /api/v1/countries/{country_code}/guidance
POST   /api/v1/quality/check

GET    /api/v1/applications
POST   /api/v1/applications
PATCH  /api/v1/applications/{application_id}

GET    /api/v1/templates
GET    /api/v1/settings
PATCH  /api/v1/settings
```

### 8.6 Background task strategy

Use RQ + Redis for tasks that may exceed a normal API request:

- DOCX/PDF parsing for larger files.
- Large export generation.
- Optional OCR provider requests.
- Cleanup of expired temporary files.
- Email delivery where synchronous delivery is unreliable.

Task records should persist in PostgreSQL independently of Redis, including:

- ID, owner, task type, payload reference, status, attempt count.
- Created/started/finished timestamps.
- Progress and safe error code.
- Retry policy and expiration.

Do not put full resume text, secrets or raw files in queue payloads; use opaque database/storage IDs. Workers must re-check user ownership and authorization. Add idempotency keys for exports/imports where duplicate execution could create side effects.

For small files, synchronous processing is acceptable with size/time limits. If Redis is down, preserve the uploaded file and allow a safe retry; do not silently lose work.

### 8.7 File storage

Use a Docker named volume for private files in a single-host deployment. Organize storage by opaque user/resource identifiers, not original filenames.

- `/app/data/uploads`
- `/app/data/exports`
- `/app/data/tmp`

Never serve private files directly from a public static directory. Downloads must pass through an authorized API endpoint or short-lived signed internal route. In production, mount persistent storage and back it up separately from the container image.

---

## 9. Repository and code organization

Suggested monorepo:

```text
roleprint/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── security.py
│   │   │   ├── database.py
│   │   │   ├── logging.py
│   │   │   ├── permissions.py
│   │   │   └── exceptions.py
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── router.py
│   │   │       └── endpoints/
│   │   ├── modules/
│   │   │   ├── identity/
│   │   │   ├── dashboard/
│   │   │   ├── profiles/
│   │   │   ├── resumes/
│   │   │   ├── templates/
│   │   │   ├── documents/
│   │   │   ├── job_match/
│   │   │   ├── country_lens/
│   │   │   ├── quality/
│   │   │   ├── applications/
│   │   │   ├── ai/
│   │   │   └── admin/
│   │   ├── workers/
│   │   └── shared/
│   ├── migrations/
│   ├── tests/
│   ├── pyproject.toml
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   │   ├── dashboard/
│   │   │   ├── career-profile/
│   │   │   ├── resumes/
│   │   │   ├── job-match/
│   │   │   ├── country-lens/
│   │   │   ├── quality-lab/
│   │   │   ├── applications/
│   │   │   └── settings/
│   │   ├── layouts/
│   │   ├── lib/
│   │   ├── styles/
│   │   └── routes/
│   ├── public/
│   ├── package.json
│   ├── vite.config.ts
│   └── Dockerfile
├── deploy/
│   ├── nginx/
│   │   └── default.conf
│   └── scripts/
├── docs/
│   ├── architecture.md
│   ├── deployment.md
│   ├── backup-restore.md
│   └── api.md
├── docker-compose.yml
├── docker-compose.override.yml
├── .env.example
├── .dockerignore
├── .gitignore
└── README.md
```

Use dependency injection for services and repositories. Keep routers thin. Add type hints to application code and enforce formatting/linting in CI (Ruff, mypy or pyright as appropriate). Use Alembic migrations from the first commit.

---

## 10. Data model

Use PostgreSQL relational tables. Use JSONB for flexible metadata, country pack values and immutable resume snapshots, not as a substitute for relational integrity. Every user-owned record must have an owner relationship.

### 10.1 Core entities

- `users`: identity, email, password hash, verification, status, timestamps and deletion state.
- `sessions` or `refresh_tokens`: hashed token/session identifier, user, expiry, revocation and device metadata.
- `user_settings`: default country, language, AI enablement and privacy preferences.
- `career_profiles`: profile name, headline, summary, contact and professional links.
- `experiences`: title, employer, location, type, dates, description and sort order.
- `experience_bullets`: text, evidence note, optional user-provided metric and order.
- `education`: institution, qualification, field, location, dates and details.
- `projects`: name, role, description, technologies, URL and dates.
- `skills`: name, category, proficiency, last-used date and order.
- `skill_evidence`: relationship between a skill and a profile experience/project.
- `certifications`, `languages`, `awards`, `publications`, `volunteering`: normalized profile entities.
- `resumes`: owner, source profile, title, target role/country, template and status.
- `resume_versions`: immutable numbered snapshots, source type/reference, content JSONB, change summary and timestamp.
- `templates`: slug, name, category, ATS level, version, configuration and activation.
- `job_descriptions`: owner, company, role, country, description text, optional source URL and timestamp.
- `job_match_reports`: owner, JD, resume version, analysis JSONB, coverage score and timestamp.
- `applications`: owner, JD, resume/version, status, applied date and notes.
- `country_rules`: country code, rule key/value, source URL, review date and active flag.
- `uploads`: owner, original display name, opaque storage key, MIME, size, SHA-256, status and expiry.
- `ai_provider_settings`: scope, owner if user-specific, provider, endpoint, model, encrypted key and settings.
- `ai_usage`: owner, provider/model/action, usage estimate, status and timestamp.
- `audit_logs`: actor, action, entity, redacted metadata and timestamp.
- `background_tasks`: task state, owner, type, payload reference, attempts, progress and timestamps.
- `subscriptions`/`usage_quotas`: optional billing-ready entities; no payment gateway is required for MVP.

### 10.2 Database rules

- Use UUIDs or non-sequential public identifiers for externally visible resources; IDs are not authorization.
- Add foreign keys, ownership indexes and common lookup indexes.
- Use transactions for multi-entity profile/resume updates.
- Enforce ownership in service/policy layer.
- Never trust a client-supplied owner ID.
- Use optimistic locking/version numbers for editor updates.
- Keep historical resume snapshots immutable.
- Add Alembic migrations and deterministic seed scripts.
- Version templates and country packs.
- Implement permanent deletion and a documented backup-retention policy.

---

## 11. Document import and export engineering

### 11.1 Upload policy

Initial formats:

- DOCX.
- Text-based PDF.
- TXT.

Suggested initial limits, configurable:

- 5 MB per file.
- 10 pages for initial PDF parsing.
- Three imports per minute per account.
- Reject encrypted/password-protected files in first release with a clear explanation.

### 11.2 Security controls

- Validate extension, MIME type and file signature; never trust browser MIME.
- Generate random storage names; never use original filename as a path.
- Protect against path traversal, ZIP bombs and archive extraction attacks.
- For DOCX ZIP containers, limit entry count, expanded size and nesting.
- Do not execute macros or embedded content.
- Store uploads outside public static directories.
- Apply CSRF protection where cookie authentication is used and strict authorization always.
- Add malware scanning only if a supported scanner is deployed; do not claim scanning otherwise.
- Delete temporary files after processing.
- Make retention configurable and visible.
- Limit CPU, memory and execution time for document parsing.

### 11.3 Parsing pipeline

```text
Upload request
  -> Authenticate and authorize
  -> Validate size, signature and format
  -> Store privately with opaque key
  -> Extract text (DOCX/PDF/TXT)
  -> Normalize whitespace and line breaks
  -> Detect likely sections
  -> Parse candidate fields
  -> Assign confidence and provenance
  -> Present review/correction UI
  -> User confirms
  -> Save structured Career DNA
```

Parsing must be conservative. Uncertain dates, employers, titles and qualifications remain unconfirmed until the user reviews them. Preserve source text snippets so the user can understand where a candidate value came from.

Scanned PDFs should be detected. Do not pretend text extraction succeeded. OCR remains an optional later integration.

### 11.4 Export pipeline

```text
Immutable Resume Version Snapshot
  -> Validate required fields
  -> Resolve template and template version
  -> Build semantic document model
  -> Render DOCX or PDF
  -> Re-open/extract generated text
  -> Validate text order and required content
  -> Store privately
  -> Authorized download
  -> Record export event
```

DOCX and PDF renderers use the same content model but separate implementations. Never generate a production resume PDF by taking a screenshot of the browser preview.

### 11.5 Export quality

- Stable margins and typography.
- Prevent orphaned headings where practical.
- Keep role headings with their first bullet.
- Keep dates and role metadata together.
- Use Unicode-capable fonts.
- Verify links and text extraction.
- Test in Microsoft Word and common PDF readers.
- Offer DOCX when users need further editing.
- Respect employer-requested format.

---

## 12. Security, privacy and compliance

Career data is sensitive personal information. Security is a core product requirement.

### 12.1 Security baseline

- HTTPS in production.
- Argon2id password hashing.
- Secure, HttpOnly, SameSite cookies if using cookie sessions.
- CSRF protection for cookie-authenticated state-changing requests.
- Session/token rotation and revocation.
- Pydantic validation and explicit output serialization.
- SQLAlchemy parameterized queries; never build SQL from untrusted strings.
- Rate limits for login, reset, upload and AI endpoints.
- Short-lived, single-use password reset tokens.
- Ownership checks on every object access.
- Secrets supplied through environment/secrets files, never committed to source.
- Encrypt provider API keys at rest using a key stored separately from the database.
- Strict file validation and private storage.
- Security headers and restrictive CORS policy.
- Do not log API keys, full resume contents or sensitive request bodies.
- Pin dependencies and scan images/dependencies before release.
- Run containers as non-root where possible.
- Use read-only root filesystems where practical and explicit writable volumes.
- Do not expose PostgreSQL or Redis ports publicly in production.

### 12.2 Privacy controls

- Explain what data is stored and why.
- Explicit consent before sending personal data to external AI.
- Allow redaction of name, email, phone and address before AI processing.
- Provide data export and account deletion.
- Provide upload deletion and clear temporary-file retention.
- Avoid collecting date of birth, photo, marital status, nationality or other sensitive fields unless user chooses a specific field for a specific market/application.
- Never infer sensitive characteristics from a resume.
- Publish privacy policy and terms suitable for target jurisdictions.

### 12.3 Multi-user isolation

Every user-owned table/resource must be scoped to the authenticated user. Automated tests must attempt cross-account reads, updates, deletes, exports and downloads. UUIDs are not a substitute for authorization.

### 12.4 Threat model

Include at minimum:

- Broken object-level authorization.
- Malicious DOCX/PDF and ZIP bombs.
- Stored/reflected XSS from imported content.
- SQL injection.
- CSRF/session theft.
- Prompt injection inside resumes/job descriptions.
- SSRF through optional URL import or AI base URL configuration.
- Secret leakage in logs, frontend bundles or backups.
- Container privilege escalation and exposed internal ports.

Disable arbitrary URL fetching by default. If URL import is later implemented, use allowlists or strict egress controls, block private/link-local/metadata IP ranges, validate redirects and apply timeouts.

---

## 13. Docker and deployment architecture

### 13.1 Container services

The Compose stack should contain:

| Service | Required profile | Responsibility |
|---|---|---|
| `proxy` | core | Nginx reverse proxy and frontend static files |
| `api` | core | FastAPI application |
| `db` | core | PostgreSQL persistent database |
| `redis` | full | Queue broker/cache |
| `worker` | full | RQ background task worker |
| `scheduler` | optional full | Scheduled cleanup/maintenance tasks |

For local development, a frontend dev server may run separately with hot reload. For production, build frontend assets into a static image served by Nginx.

### 13.2 Docker Compose requirements

Provide:

- `docker-compose.yml` with named volumes and health checks.
- `.env.example` with safe placeholders only.
- Multi-stage backend and frontend Dockerfiles.
- Non-root runtime user.
- Pinned base image versions and dependency lock files.
- Internal Docker network.
- Restart policies appropriate to production.
- Resource guidance and configurable upload limits.
- Health checks for API and database.
- Database initialization and Alembic migration command.
- Persistent volumes for PostgreSQL and private file storage.
- No published database/Redis ports by default in production.
- Optional development override file with exposed dev ports and bind mounts.

The stack must not rely on files being present only inside a disposable container layer.

### 13.3 Example Compose topology

```yaml
services:
  proxy:
    build:
      context: .
      dockerfile: deploy/nginx/Dockerfile
    ports:
      - "${HTTP_PORT:-8080}:80"
    depends_on:
      api:
        condition: service_healthy
    networks: [roleprint]
    restart: unless-stopped

  api:
    build:
      context: ./backend
    env_file: .env
    environment:
      DATABASE_URL: postgresql+psycopg://roleprint:${DB_PASSWORD}@db:5432/roleprint
      REDIS_URL: redis://redis:6379/0
      STORAGE_ROOT: /app/data
    volumes:
      - roleprint_data:/app/data
    depends_on:
      db:
        condition: service_healthy
    networks: [roleprint]
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live')"]
      interval: 30s
      timeout: 5s
      retries: 3
    restart: unless-stopped

  db:
    image: postgres:16
    environment:
      POSTGRES_DB: roleprint
      POSTGRES_USER: roleprint
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    volumes:
      - postgres_data:/var/lib/postgresql/data
    networks: [roleprint]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U roleprint -d roleprint"]
      interval: 10s
      timeout: 5s
      retries: 5
    restart: unless-stopped

  redis:
    image: redis:7-alpine
    profiles: ["full"]
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    networks: [roleprint]
    restart: unless-stopped

  worker:
    build:
      context: ./backend
    profiles: ["full"]
    command: ["python", "-m", "app.workers.run"]
    env_file: .env
    environment:
      DATABASE_URL: postgresql+psycopg://roleprint:${DB_PASSWORD}@db:5432/roleprint
      REDIS_URL: redis://redis:6379/0
      STORAGE_ROOT: /app/data
    volumes:
      - roleprint_data:/app/data
    depends_on:
      db:
        condition: service_healthy
      redis:
        condition: service_started
    networks: [roleprint]
    restart: unless-stopped

volumes:
  postgres_data:
  roleprint_data:
  redis_data:

networks:
  roleprint:
    driver: bridge
```

This is a topology example, not a complete production configuration. The implementation must include Nginx routing, secrets handling, resource limits, TLS configuration and a working `core` profile that does not attempt to connect to Redis when it is disabled. Use a Compose-compatible optional queue configuration rather than assuming the Redis service always exists.

### 13.4 Environment configuration

`.env.example` should document:

```dotenv
APP_ENV=production
APP_SECRET_KEY=replace-with-long-random-secret
APP_ENCRYPTION_KEY=replace-with-independent-encryption-key
PUBLIC_BASE_URL=http://localhost:8080
HTTP_PORT=8080

DB_PASSWORD=replace-with-strong-password
DATABASE_URL=postgresql+psycopg://roleprint:...@db:5432/roleprint

QUEUE_ENABLED=false
REDIS_URL=redis://redis:6379/0

SMTP_HOST=
SMTP_PORT=587
SMTP_USERNAME=
SMTP_PASSWORD=
SMTP_FROM_ADDRESS=

AI_ENABLED=false
AI_PROVIDER=
AI_BASE_URL=
AI_MODEL=
AI_API_KEY=
```

Never commit real credentials. Validate required settings at startup and fail with clear, non-secret error messages. Keep encryption keys separate from database backups.

### 13.5 Docker Desktop deployment

1. Install Docker Desktop and enable the Compose integration.
2. Clone or extract the Roleprint release bundle.
3. Copy `.env.example` to `.env`.
4. Set strong unique secrets and database password.
5. Start core services: `docker compose up -d --build`.
6. Run migrations: `docker compose exec api alembic upgrade head`.
7. Create the initial administrator through a documented one-time command or secure bootstrap flow.
8. Open the configured local URL, e.g. `http://localhost:8080`.
9. Verify `/health/ready`, registration, import, export and backup.
10. For background processing, enable the `full` profile and set `QUEUE_ENABLED=true`.

Include PowerShell and shell command equivalents in the deployment guide where syntax differs.

### 13.6 Linux Docker deployment

1. Install Docker Engine and Docker Compose plugin from the operating system's supported repository.
2. Create a dedicated deployment directory and non-root operator account.
3. Transfer the release bundle or clone the repository.
4. Configure `.env` with production secrets.
5. Configure DNS and TLS at Nginx or an upstream reverse proxy.
6. Restrict host firewall to required public ports.
7. Run `docker compose up -d --build`.
8. Apply Alembic migrations.
9. Verify health checks and application journeys.
10. Configure automated database and file-volume backups.
11. Document upgrade and rollback procedures.

Do not publish PostgreSQL or Redis ports to the host unless a specific administrative requirement exists. If remote database administration is required, use a private network or SSH tunnel.

### 13.7 Upgrades and rollback

- Tag every release and pin image/dependency versions.
- Back up database and private file volume before migrations.
- Run migrations as a one-off deployment step, not independently in every API replica.
- Use backward-compatible expand/migrate/contract schema changes.
- Keep previous application images available for rollback.
- Do not roll back database schema automatically if data migrations are destructive; restore from tested backup or use a forward fix.
- Store user data in named volumes, never in image layers.

---

## 14. Admin and operational capabilities

Admin Console:

- User list, status and basic usage statistics.
- Template management and activation.
- Country rule management with source/review date.
- AI provider settings and enable/disable controls.
- Global/per-user AI quotas.
- Feature flags.
- Upload size and retention settings.
- Diagnostics: app version, Python version, DB connectivity, storage writable, Redis/worker status, SMTP test and migration state.
- Audit log viewer with sensitive content redacted.
- Restricted error log viewer.
- Maintenance mode and release information.

Never show raw API keys after saving. Show provider, model, endpoint and masked-key status.

Operational endpoints:

- `/health/live`: process is running.
- `/health/ready`: required dependencies are ready.
- `/metrics`: optional protected metrics endpoint; do not expose publicly without controls.

---

## 15. Monetization-ready design

Possible tiers:

| Feature | Free | Plus |
|---|---|---|
| Career profile | Included | Included |
| Basic templates | Included | All templates |
| Resume versions | Limited | Higher/unlimited fair-use limit |
| DOCX/PDF exports | Limited monthly quota | Higher quota |
| Job analysis | Basic/manual | Advanced/AI-assisted |
| Country Lens | Core guidance | Expanded guidance |
| Cover letters | Manual/basic | AI-assisted |
| Application tracker | Basic | Advanced |
| AI provider | User's own key or limited hosted quota | Configurable quota |

Do not charge users to export their own data or delete their account. If hosted AI is offered, disclose costs and enforce quotas.

---

## 16. Delivery roadmap and phases

### Phase 0 — Product discovery and technical validation

**Deliverables**
- Confirm product positioning and MVP boundaries.
- Validate Docker Desktop and target Linux host versions.
- Validate PostgreSQL persistence, private volume mounts and backup/restore.
- Prove DOCX/PDF import and export libraries in the target containers.
- Define frontend design system and key wireframes.
- Define initial country packs and template specifications.
- Create architecture decision records and risk register.

**Acceptance criteria**
- Fresh Docker Compose deployment starts from documented steps.
- Database data and uploaded files survive container recreation.
- A DOCX and text-based PDF can be generated and reopened.
- Private files cannot be accessed through static public URLs.
- Health checks and migrations work reliably.

### Phase 1 — Platform foundation and identity

**Deliverables**
- FastAPI application skeleton and versioned API.
- React/TypeScript frontend shell.
- Dockerfiles, Compose core/full profiles and Nginx configuration.
- PostgreSQL schema and Alembic migrations.
- Authentication, verification, password reset and account deletion.
- Settings, RBAC, audit foundation and shared UI components.
- Admin diagnostics.

**Acceptance criteria**
- Registration/login/reset work.
- User ownership is enforced across all initial resources.
- Core stack starts with one documented Compose command.
- No secret is committed or exposed to the browser.
- API and database health checks pass.

### Phase 2 — Career DNA profile

**Deliverables**
- Profile dashboard.
- Employment, achievements, education, skills, projects, certifications, languages and awards.
- Evidence relationships.
- Reordering and validation.
- Profile completeness.
- Structured profile export/import.

**Acceptance criteria**
- User can create a complete profile without AI.
- Data persists across logout and container restart.
- Profile data can be reused in multiple resumes.

### Phase 3 — Resume editor and template engine

**Deliverables**
- Create resumes from Career DNA.
- Section selection, visibility and ordering.
- Live preview and autosave.
- Immutable version snapshots.
- Eight launch templates.
- DOCX/PDF renderers.
- Export validation.

**Acceptance criteria**
- Template switching never loses content.
- User can create at least two distinct versions from one profile.
- Export content matches the selected snapshot.
- ATS-safe templates are semantic and single-column.

### Phase 4 — Legacy resume import

**Deliverables**
- Secure upload flow.
- DOCX/PDF/TXT extraction.
- Section and field parser.
- Confidence/provenance indicators.
- Import review and correction UI.
- Scanned PDF detection and explanatory fallback.
- Optional RQ worker for larger imports.

**Acceptance criteria**
- Supported resumes can be imported and reviewed.
- Uncertain fields are not silently accepted.
- Original files are private and deletable.
- Malformed and oversized files are rejected safely.

### Phase 5 — Job Match Studio and Country Lens

**Deliverables**
- Job description input and structured analysis.
- Rule-based skill/requirement matching.
- Supported/partial/gap categories.
- Tailored resume creation.
- Initial country packs.
- Country-specific warnings and spelling/terminology settings.
- Application tracker foundation.

**Acceptance criteria**
- Tailoring never overwrites Career DNA.
- Every match traces to a profile item or is marked unsupported.
- Country rules are visible and reviewable.
- User can create/export a role- and country-specific version.

### Phase 6 — Quality Lab and Application Packs

**Deliverables**
- Content and consistency checks.
- Plain-text extraction preview.
- ATS layout-risk checks.
- Keyword coverage report.
- Cover letter editor.
- Application Pack and status tracking.
- Resume version comparison.

**Acceptance criteria**
- Quality Lab detects seeded content/formatting problems.
- No guaranteed ATS-success claims.
- User can group resume, JD, cover letter and notes.

### Phase 7 — Optional AI integration

**Deliverables**
- Provider adapter interface.
- Admin/user AI configuration.
- Encrypted API key storage.
- AI actions for summary, achievements, job analysis, tailoring and cover letters.
- Strict structured output validation.
- Consent/redaction flow.
- Usage tracking and quotas.
- Failure fallback and optional self-hosted OpenAI-compatible endpoint support.

**Acceptance criteria**
- Product remains fully usable with AI disabled.
- Suggestions require explicit user approval.
- Unsupported facts cannot be silently persisted.
- Provider failures/timeouts do not corrupt resume data.

### Phase 8 — Hardening, release and optimization

**Deliverables**
- Cross-browser/mobile testing.
- Accessibility review.
- Security and tenant-isolation testing.
- Container image/dependency scanning.
- Load and document-size testing.
- Backup/restore runbook.
- Privacy policy, terms and help documentation.
- Production monitoring and release procedure.
- Privacy-preserving product analytics.

**Acceptance criteria**
- Critical security issues resolved.
- Backup restoration tested.
- Core journeys work without AI.
- Deployment, upgrade and rollback procedures documented.
- Fresh installation and upgrade tested on Docker Desktop and Linux.

### MVP boundary

A focused first release should deliver Phases 1–5 with a polished template catalogue, followed by Quality Lab/Application Packs. AI can be a separate optional release. Do not delay the core product for AI.

---

## 17. Testing strategy

### 17.1 Automated tests

- Unit tests for profile validation, dates, country rules, matching and coverage scoring.
- Repository/service integration tests against PostgreSQL.
- API authorization tests across multiple users.
- Import tests: valid, malformed, encrypted, oversized and image-only files.
- Export tests: file integrity, text order, missing content and page count.
- AI adapter tests with mocked providers and malicious prompt-injection fixtures.
- Rate-limit, CSRF, session and password-reset tests.
- Queue retry/idempotency tests.
- Migration tests from a clean database and previous supported release.

### 17.2 End-to-end and manual tests

- Playwright tests for registration, onboarding, profile, editor, import, match and export.
- Chrome, Firefox, Edge and Safari where available.
- Desktop, tablet and mobile layouts.
- Keyboard-only operation and screen reader labels.
- Open DOCX in Word/LibreOffice and PDF in common readers.
- Inspect plain-text copy/paste order.
- Compare exported output against preview.
- Recreate containers and verify data persistence.

### 17.3 Representative synthetic profiles

- Graduate with no employment history.
- Experienced technical professional.
- Executive with long career history.
- Career changer.
- International applicant adapting between countries.
- Applicant with employment gaps.
- Candidate with many projects/certifications.
- Academic profile requiring a longer CV.

Never use real resumes as test fixtures without explicit permission and safeguards.

---

## 18. Performance, reliability and scaling

Targets must be measured on the actual host:

- Dashboard/API ordinary reads: target under 2 seconds on a healthy single-host deployment.
- Normal saves: target under 1 second.
- Editor preview: avoid full-page reload for every field change.
- Imports: enforce file/page/time limits and show progress/failure.
- Exports: render from immutable snapshot and avoid repeated work.
- Database: index ownership and lookup fields; paginate large lists.
- Cache public template/country metadata; never put private resume content in shared cache.
- Use bounded worker concurrency and resource limits.
- Graceful errors must preserve unsaved content.

### 18.1 Initial deployment sizing guidance

Document and test at least these profiles:

- **Development:** 2–4 CPU cores, 8 GB RAM, modest local volume.
- **Small single-host production:** 4 CPU cores, 8–16 GB RAM, SSD-backed persistent volumes.
- **Larger single-host deployment:** tune API workers, PostgreSQL and worker concurrency based on measured load.

These are starting points, not guarantees. PDF rendering and document parsing can be memory-intensive; limit concurrency and file size.

### 18.2 Scaling path

Start with one Compose host and a modular monolith. If growth requires it:

1. Separate worker capacity from API capacity.
2. Move PostgreSQL to a dedicated host/managed service if operationally justified.
3. Add object storage behind a storage adapter.
4. Add multiple API replicas behind a load balancer.
5. Introduce Kubernetes only if operational scale and team capability justify it.

Do not split modules into microservices merely to anticipate scale.

---

## 19. Backup, restore and disaster recovery

- Back up PostgreSQL using `pg_dump` or a tested physical backup strategy.
- Back up private uploads/exports volume separately.
- Encrypt off-host backups.
- Keep encryption keys separate from database and file backups.
- Define retention and recovery objectives.
- Test full restore to a clean Docker environment regularly.
- Keep application images/releases separate from user data.
- Include scripts for backup and restore; document safe handling of secrets.
- Ensure account deletion and retention policies account for backup expiry.

A backup is not considered valid until restoration has been tested.

---

## 20. Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Docker host resources are limited | Slow imports/exports | Enforce limits, bounded workers, monitor memory |
| PDF extraction varies | Incorrect imported profile | Confidence review; support DOCX/TXT; never guess silently |
| Scanned PDFs require OCR | Import appears broken | Detect image-only files; explain limitation; optional OCR later |
| ATS differs by vendor | Misleading claims | Conservative templates and extraction diagnostics |
| AI invents achievements | User credibility risk | Evidence-linked suggestions, strict schemas and approval |
| Country guidance becomes outdated | Poor advice | Versioned packs with sources and review dates |
| AI provider unavailable/costly | Disrupted feature | Optional adapters, quotas and manual fallback |
| Redis unavailable | Background tasks delayed | Core profile/edit flows remain available; synchronous fallback for small tasks |
| Resume data exposure | Serious privacy harm | Private volumes, ownership tests, encryption and minimal logs |
| Docker volume loss | Data loss | Backup/restore automation and tested recovery |
| Scope grows excessively | Delayed launch | Phased roadmap and strict MVP boundary |

---

## 21. Success metrics

Measure usefulness without collecting resume text or unnecessary personal information.

**Activation**
- Onboarding completion.
- Career profile creation.
- Time to first saved resume.

**Engagement**
- Resume versions per active user.
- Use of job tailoring and country adaptation.
- 7-day and 30-day return usage.

**Quality**
- Import correction rate.
- Export failure rate.
- Exports passing text extraction checks.
- Acceptance/edit/rejection rate of suggestions.
- Formatting-related support tickets.

**Reliability**
- API error rate.
- Import/export latency.
- Queue retry/failure rate.
- Email delivery success.
- Backup restore test success.

**Business**
- Free-to-paid conversion.
- AI cost per active AI user.
- Subscription cancellation/refund rates.

---

## 22. Future roadmap

After the first stable release:

- Additional country packs and localized templates.
- Additional document languages and right-to-left layout.
- LinkedIn/profile import only through permitted, user-authorized methods.
- Portfolio website generated from Career DNA.
- Reference list and project portfolio exports.
- Interview preparation based on saved job applications.
- Job search integrations through official APIs or permitted sources.
- Browser extension for saving job descriptions with user action.
- Shared review links with expiry and explicit consent.
- Career progress timeline and skills-gap learning plan.
- Optional OCR service for scanned documents.
- Optional hosted AI plan with transparent quotas.
- Team/career-coach workspace with explicit sharing and revocation.

---

## 23. Recommended MVP scope and launch checklist

**Must ship**
- Responsive account/dashboard experience.
- Career DNA master profile.
- Multiple resume versions.
- 6–8 polished templates.
- ATS-oriented single-column templates.
- DOCX/PDF export.
- DOCX/PDF/TXT import with review/correction.
- Rule-based job description analysis and matching.
- Country Lens with a small reviewed initial set.
- Basic Quality Lab and text extraction preview.
- Docker Compose deployment for Docker Desktop and Linux.
- AI disabled by default or optional through adapter.

**Can follow**
- Advanced AI writing/tailoring.
- Cover letter generation.
- Application tracker enhancements.
- More country packs.
- OCR for scanned resumes.
- Paid plans and hosted AI credits.
- Interview preparation and job-source integrations.

### Launch checklist

- [ ] User can register, log in, reset password and delete account.
- [ ] User can build a complete profile without AI.
- [ ] User can import a supported resume and confirm extracted data.
- [ ] User can create multiple resumes from one profile.
- [ ] User can tailor a version to a pasted job description.
- [ ] User can select a country and review guidance.
- [ ] User can export DOCX and text-based PDF.
- [ ] ATS-oriented templates use semantic reading order.
- [ ] Quality checks explain risks without promising ATS success.
- [ ] Cross-account file/data access tests pass.
- [ ] AI can be disabled without breaking core workflows.
- [ ] Data persists across container recreation.
- [ ] Backup restoration is tested.
- [ ] Fresh deployment and upgrade work on Docker Desktop and Linux.

---

## 24. Final architecture recommendation

Build Roleprint around:

**Career DNA → Resume Studio → Job Match Studio → Country Lens → Quality Lab → Application Pack**

Use a Python/FastAPI modular monolith with a React/TypeScript frontend, PostgreSQL, Alembic, Nginx and Docker Compose. Add Redis/RQ for background processing as an optional `full` deployment profile. Keep AI behind a provider adapter and disabled by default.

The differentiators remain unchanged:

1. One reusable, evidence-based master career profile.
2. Multiple traceable, job-specific resume versions.
3. Country-aware adaptation with transparent rules.
4. Explainable matching that distinguishes evidence from gaps.
5. Reliable DOCX/PDF output and practical ATS-readability checks.
6. Optional AI that never fabricates career history.
7. A maintainable deployment that runs consistently on Docker Desktop and Linux containers.

This architecture is deliberately a modular monolith rather than microservices. It provides a clean path from a local developer setup to a single Linux Docker host and, if justified later, to a horizontally scaled deployment.

---

## 25. Reference material

These references inform ATS-readability guidance; they do not imply all ATS platforms behave identically.

- University of Virginia Career Center — [Navigating Applicant Tracking Systems](https://career.virginia.edu/navigating-ats/)
- Virginia Tech Career and Professional Development — [ATS-Friendly Resumes](https://career.vt.edu/resources/applicant-tracking-systems-ats-friendly-resumes/)
- U.S. Department of Labor — [Resume Essentials Participant Guide (2026)](https://www.dol.gov/sites/dolgov/files/VETS/files/ResumeEssentials_PG_Interactive_Feb2026.pdf)
- Roche Careers — [Resume Parsing FAQ](https://careers.roche.com/global/en/resume-parsing-faq)
- University of Connecticut — [Applicant Tracking Systems](https://career.uconn.edu/applicant-tracking-systems/)

Country packs must be researched and reviewed against current local career guidance and employer instructions before release. Do not treat the initial country list as a claim that every country has one universal CV standard.
