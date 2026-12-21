"""Job Match Studio: analyse a job description, match it to Career DNA and create tailored resumes."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, NotFound
from app.modules.applications.models import Application
from app.modules.audit.models import record_audit
from app.modules.countries.catalog import get_pack
from app.modules.jobmatch.analyze import analyze_job_description
from app.modules.jobmatch.match import apply_suggestions, build_suggestions, match_profile
from app.modules.jobmatch.models import JobAnalysis
from app.modules.profiles.service import full_profile
from app.modules.resumes import service as resumes
from app.modules.resumes.schemas import ResumeContent, ResumeCreate


def _profile_terms(profile: dict) -> tuple[str, ...]:
    terms = [s["name"] for s in profile["skills"]]
    for e in profile["experiences"]:
        terms.extend(e["technologies"])
    for p in profile["projects"]:
        terms.extend(p["technologies"])
    return tuple(dict.fromkeys(terms))


def run_analysis(profile: dict, jd_text: str, title: str, country_code: str) -> tuple[dict, dict]:
    analysis = analyze_job_description(jd_text, title, _profile_terms(profile))
    result = match_profile(analysis, profile)
    pack = get_pack(country_code)
    result["suggestions"] = build_suggestions(analysis, result, profile, pack["section_order"] if pack else None)
    return analysis, result


def analysis_out(a: JobAnalysis, detail: bool = True) -> dict:
    out = {
        "id": a.id, "title": a.title, "company": a.company, "country_code": a.country_code,
        "application_id": a.application_id, "resume_id": a.resume_id, "created_at": a.created_at,
        "updated_at": a.updated_at, "coverage": (a.result or {}).get("coverage", {}).get("score", 0),
        "counts": (a.result or {}).get("counts", {}),
    }
    if detail:
        out |= {"jd_text": a.jd_text, "analysis": a.analysis, "result": a.result}
    return out


def _owned_application(db: Session, owner_id: uuid.UUID, app_id: uuid.UUID) -> Application:
    a = db.get(Application, app_id)
    if a is None or a.owner_id != owner_id:
        raise NotFound("Application not found.")
    return a


def create_analysis(db: Session, owner_id: uuid.UUID, *, jd_text: str, title: str, company: str,
                    country_code: str, application_id: uuid.UUID | None) -> JobAnalysis:
    app = None
    if application_id:
        app = _owned_application(db, owner_id, application_id)
        jd_text = jd_text or app.job_description
        title = title or app.role
        company = company or app.company
        country_code = country_code or app.country_code
    if len(jd_text.strip()) < 40:
        raise AppError("Paste the full job description (at least a few lines) to analyse it.", code="jd_too_short")
    profile = full_profile(db, owner_id)
    analysis, result = run_analysis(profile, jd_text, title, country_code)
    a = JobAnalysis(owner_id=owner_id, title=title, company=company, country_code=country_code.upper(),
                    jd_text=jd_text, analysis=analysis, result=result, application_id=app.id if app else None)
    db.add(a)
    if app is not None and not app.job_description:
        app.job_description = jd_text
    db.flush()
    record_audit(db, "jobmatch.analyzed", actor_id=owner_id, entity_type="job_analysis", entity_id=a.id,
                 meta={"requirements": len(analysis["requirements"])})
    db.commit()
    db.refresh(a)
    return a


def get_owned(db: Session, owner_id: uuid.UUID, analysis_id: uuid.UUID) -> JobAnalysis:
    a = db.get(JobAnalysis, analysis_id)
    if a is None or a.owner_id != owner_id:
        raise NotFound("Job analysis not found.")
    return a


def list_analyses(db: Session, owner_id: uuid.UUID) -> list[JobAnalysis]:
    return list(db.scalars(select(JobAnalysis).where(JobAnalysis.owner_id == owner_id)
                           .order_by(JobAnalysis.created_at.desc())))


def refresh(db: Session, owner_id: uuid.UUID, analysis_id: uuid.UUID) -> JobAnalysis:
    """Re-run matching after the user has updated their Career DNA."""
    a = get_owned(db, owner_id, analysis_id)
    a.analysis, a.result = run_analysis(full_profile(db, owner_id), a.jd_text, a.title, a.country_code)
    db.commit()
    db.refresh(a)
    return a


def delete(db: Session, owner_id: uuid.UUID, analysis_id: uuid.UUID) -> None:
    db.delete(get_owned(db, owner_id, analysis_id))
    db.commit()


def tailor(db: Session, owner_id: uuid.UUID, analysis_id: uuid.UUID, *, accepted: list[str],
           template_slug: str, title: str) -> dict:
    """Create a NEW resume from Career DNA and apply only the accepted suggestions. Career DNA is untouched."""
    a = get_owned(db, owner_id, analysis_id)
    default_title = " – ".join(x for x in (a.title, a.company) if x) or "Tailored resume"
    r = resumes.create_from_profile(db, owner_id, ResumeCreate(
        title=(title or default_title)[:200], target_role=a.title[:200], target_country=a.country_code,
        template_slug=template_slug,
    ))
    suggestions = a.result.get("suggestions", [])
    content, applied = apply_suggestions(r.content, suggestions, set(accepted))
    r.content = ResumeContent.model_validate(content).model_dump()
    r.lock_version += 1
    resumes._snapshot(db, r, "tailored", f"Tailored to {default_title} ({len(applied)} suggestions applied)",
                      source_ref=str(a.id))
    a.resume_id = r.id
    record_audit(db, "resume.tailored", actor_id=owner_id, entity_type="resume", entity_id=r.id,
                 meta={"analysis_id": str(a.id), "applied": len(applied)})
    db.commit()
    return {"resume_id": r.id, "applied": applied}


def export_analyses_json(db: Session, owner_id: uuid.UUID) -> list[dict]:
    return [{"title": a.title, "company": a.company, "country_code": a.country_code, "jd_text": a.jd_text,
             "created_at": a.created_at.isoformat(), "coverage": analysis_out(a, False)["coverage"]}
            for a in list_analyses(db, owner_id)]
