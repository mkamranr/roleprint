"""Cover letters: create (starter or blank), edit with optimistic locking, export, and link to applications."""
from __future__ import annotations

import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, Conflict, NotFound, RateLimited
from app.core.security import rate_limiter
from app.modules.applications.models import Application
from app.modules.audit.models import record_audit
from app.modules.coverletters import render
from app.modules.coverletters.models import CoverLetter
from app.modules.coverletters.schemas import CoverLetterContent, CoverLetterCreate, CoverLetterPatch
from app.modules.coverletters.starter import blank_letter, build_starter, placeholders
from app.modules.jobmatch.models import JobAnalysis
from app.modules.profiles.service import full_profile
from app.modules.resumes import service as resumes
from app.modules.templates.catalog import BY_SLUG, get_template

MIME = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def letter_out(c: CoverLetter, detail: bool = True) -> dict:
    out = {
        "id": c.id, "title": c.title, "application_id": c.application_id, "resume_id": c.resume_id,
        "job_analysis_id": c.job_analysis_id, "template_slug": c.template_slug, "country_code": c.country_code,
        "lock_version": c.lock_version, "created_at": c.created_at, "updated_at": c.updated_at,
        "placeholders": len(placeholders(c.content)),
    }
    if detail:
        out |= {"content": c.content, "sources": c.sources or []}
    return out


def _owned(db: Session, model, owner_id: uuid.UUID, obj_id: uuid.UUID | None, label: str):
    if obj_id is None:
        return None
    obj = db.get(model, obj_id)
    if obj is None or obj.owner_id != owner_id:
        raise NotFound(f"{label} not found.")
    return obj


def get_owned(db: Session, owner_id: uuid.UUID, letter_id: uuid.UUID) -> CoverLetter:
    return _owned(db, CoverLetter, owner_id, letter_id, "Cover letter")


def list_letters(db: Session, owner_id: uuid.UUID, application_id: uuid.UUID | None = None) -> list[CoverLetter]:
    q = select(CoverLetter).where(CoverLetter.owner_id == owner_id)
    if application_id:
        q = q.where(CoverLetter.application_id == application_id)
    return list(db.scalars(q.order_by(CoverLetter.updated_at.desc())))


def create(db: Session, owner_id: uuid.UUID, body: CoverLetterCreate) -> CoverLetter:
    app = _owned(db, Application, owner_id, body.application_id, "Application")
    analysis = _owned(db, JobAnalysis, owner_id, body.job_analysis_id, "Job analysis")
    resume = resumes.get_owned(db, owner_id, body.resume_id) if body.resume_id else None
    if analysis is None and app is not None:
        # Use the most recent analysis of this application, if any.
        analysis = db.scalar(select(JobAnalysis).where(JobAnalysis.owner_id == owner_id,
                                                       JobAnalysis.application_id == app.id)
                             .order_by(JobAnalysis.created_at.desc()).limit(1))
    if resume is None and app is not None and app.resume_id:
        resume = db.get(resumes.Resume, app.resume_id)
    if body.template_slug not in BY_SLUG:
        raise AppError("Unknown template.", code="invalid_template")

    company = (app.company if app else "") or (analysis.company if analysis else "")
    role = (app.role if app else "") or (analysis.title if analysis else "") or (resume.target_role if resume else "")
    country = ((app.country_code if app else "") or (analysis.country_code if analysis else "")
               or (resume.target_country if resume else "")).upper()
    profile = full_profile(db, owner_id)
    if body.starter:
        content, sources = build_starter(profile, role=role, company=company, country=country,
                                         analysis=analysis.analysis if analysis else None,
                                         result=analysis.result if analysis else None)
    else:
        content, sources = blank_letter(profile, company=company, country=country), []
    default_title = "Cover letter" + (f" – {role}" if role else "") + (f" at {company}" if company else "")
    c = CoverLetter(
        owner_id=owner_id, title=(body.title or default_title)[:200], application_id=app.id if app else None,
        resume_id=resume.id if resume else None, job_analysis_id=analysis.id if analysis else None,
        template_slug=(resume.template_slug if resume and body.template_slug == "meridian" else body.template_slug),
        country_code=country, content=CoverLetterContent.model_validate(content).model_dump(), sources=sources,
    )
    db.add(c)
    db.flush()
    record_audit(db, "cover_letter.created", actor_id=owner_id, entity_type="cover_letter", entity_id=c.id,
                 meta={"starter": body.starter, "facts": len(sources)})
    db.commit()
    db.refresh(c)
    return c


def update(db: Session, owner_id: uuid.UUID, letter_id: uuid.UUID, body: CoverLetterPatch) -> CoverLetter:
    c = get_owned(db, owner_id, letter_id)
    if body.lock_version != c.lock_version:
        raise Conflict("This cover letter was changed in another tab or device. Reload to see the latest version.",
                       code="edit_conflict")
    data = body.model_dump(exclude_unset=True, exclude={"lock_version"})
    if data.get("template_slug") is not None and data["template_slug"] not in BY_SLUG:
        raise AppError("Unknown template.", code="invalid_template")
    if data.get("resume_id"):
        resumes.get_owned(db, owner_id, data["resume_id"])
    for k, v in data.items():
        if v is None and k != "resume_id":
            continue
        setattr(c, k, v.upper() if k == "country_code" else v)
    c.lock_version += 1
    db.commit()
    db.refresh(c)
    return c


def delete(db: Session, owner_id: uuid.UUID, letter_id: uuid.UUID) -> None:
    db.delete(get_owned(db, owner_id, letter_id))
    db.commit()


def _filename(c: CoverLetter, fmt: str) -> str:
    base = f"{c.content.get('sender', {}).get('full_name', '')} {c.title}".strip() or "cover_letter"
    base = re.sub(r"[^A-Za-z0-9 _.-]+", " ", base)
    base = re.sub(r"[\s_]+", "_", base).strip("_.")[:80] or "cover_letter"
    return f"{base}.{fmt}"


def export(db: Session, owner_id: uuid.UUID, letter_id: uuid.UUID, fmt: str) -> tuple[bytes, str]:
    if not rate_limiter.hit(f"export:{owner_id}", 20):
        raise RateLimited("Too many exports in a short time. Please wait a minute.")
    c = get_owned(db, owner_id, letter_id)
    left = placeholders(c.content)
    if left:
        raise AppError("Replace the [bracketed] placeholders before exporting.", code="placeholders_remain",
                       status_code=422, details={"placeholders": left[:10]})
    if not any(p.strip() for p in c.content.get("paragraphs", [])):
        raise AppError("Write at least one paragraph before exporting.", code="empty_letter", status_code=422)
    style = get_template(c.template_slug)["style"]
    renderer = render.render_pdf if fmt == "pdf" else render.render_docx
    data = renderer(c.content, style, c.country_code)
    record_audit(db, "cover_letter.exported", actor_id=owner_id, entity_type="cover_letter", entity_id=c.id,
                 meta={"format": fmt})
    db.commit()
    return data, _filename(c, fmt)


def export_letters_json(db: Session, owner_id: uuid.UUID) -> list[dict]:
    return [{"title": c.title, "country_code": c.country_code, "content": c.content,
             "created_at": c.created_at.isoformat()} for c in list_letters(db, owner_id)]
