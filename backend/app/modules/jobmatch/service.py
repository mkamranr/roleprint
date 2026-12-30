"""Job Match Studio: analyse a job description, match it to Career DNA and create tailored resumes."""
from __future__ import annotations

import copy
import uuid

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, NotFound
from app.modules.applications.models import Application
from app.modules.audit.models import record_audit
from app.modules.countries.catalog import get_pack
from app.modules.jobmatch import answers as gap
from app.modules.jobmatch.analyze import analyze_job_description
from app.modules.jobmatch.match import (
    apply_suggestions, build_suggestions, content_coverage, match_profile, user_aliases,
)
from app.modules.jobmatch.models import JobAnalysis
from app.modules.profiles.service import full_profile
from app.modules.resumes import service as resumes
from app.modules.resumes.models import Resume
from app.modules.resumes.schemas import ResumeContent, ResumeCreate


def _profile_terms(profile: dict) -> tuple[str, ...]:
    terms = [s["name"] for s in profile["skills"]]
    for e in profile["experiences"]:
        terms.extend(e["technologies"])
    for p in profile["projects"]:
        terms.extend(p["technologies"])
    return tuple(dict.fromkeys(terms))


def run_analysis(profile: dict, jd_text: str, title: str, country_code: str) -> tuple[dict, dict]:
    # The user's own skill names, tools and "also known as" names extend the vocabulary.
    analysis = analyze_job_description(jd_text, title, _profile_terms(profile), user_aliases(profile))
    result = match_profile(analysis, profile)
    pack = get_pack(country_code)
    result["suggestions"] = build_suggestions(analysis, result, profile, pack["section_order"] if pack else None)
    return analysis, result


def analysis_out(a: JobAnalysis, detail: bool = True, profile: dict | None = None) -> dict:
    out = {
        "id": a.id, "title": a.title, "company": a.company, "country_code": a.country_code,
        "source_url": a.source_url,
        "application_id": a.application_id, "resume_id": a.resume_id, "created_at": a.created_at,
        "updated_at": a.updated_at, "coverage": (a.result or {}).get("coverage", {}).get("score", 0),
        "counts": (a.result or {}).get("counts", {}),
    }
    if detail:
        out |= {"jd_text": a.jd_text, "analysis": a.analysis, "result": a.result}
        if profile is not None:
            state = a.answers or {}
            out |= {"questions": gap.questions(a.result, profile, state), "places": gap.places(profile),
                    "resume_answers": list((state.get("resume_answers") or {}).values())}
    return out


def detail_out(db: Session, a: JobAnalysis) -> dict:
    """An analysis with its "Do you have this experience?" questions, checked against current Career DNA."""
    return analysis_out(a, profile=full_profile(db, a.owner_id))


def _owned_application(db: Session, owner_id: uuid.UUID, app_id: uuid.UUID) -> Application:
    a = db.get(Application, app_id)
    if a is None or a.owner_id != owner_id:
        raise NotFound("Application not found.")
    return a


def create_analysis(db: Session, owner_id: uuid.UUID, *, jd_text: str, title: str, company: str,
                    country_code: str, application_id: uuid.UUID | None, source_url: str = "") -> JobAnalysis:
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
                    jd_text=jd_text, source_url=source_url, analysis=analysis, result=result, answers={},
                    application_id=app.id if app else None)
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
    """Re-run matching after the user has updated their Career DNA. Experience answers are kept."""
    a = get_owned(db, owner_id, analysis_id)
    a.analysis, a.result = run_analysis(full_profile(db, owner_id), a.jd_text, a.title, a.country_code)
    db.commit()
    db.refresh(a)
    return a


def delete(db: Session, owner_id: uuid.UUID, analysis_id: uuid.UUID) -> None:
    """Delete an analysis. Tailored resumes and applications made from it are kept (only their link is cleared)."""
    a = get_owned(db, owner_id, analysis_id)
    db.execute(update(Resume).where(Resume.owner_id == owner_id, Resume.job_analysis_id == a.id)
               .values(job_analysis_id=None))
    record_audit(db, "jobmatch.deleted", actor_id=owner_id, entity_type="job_analysis", entity_id=a.id)
    db.delete(a)
    db.commit()


# ---------------------------------------------------------------- "Do you have this experience?"
def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def answer(db: Session, owner_id: uuid.UUID, analysis_id: uuid.UUID, *, save_to: str, answers: dict,
           custom: dict | None) -> dict:
    """Record answers to the experience questions, in Career DNA ("profile") or for one tailored resume only
    ("resume": kept with the analysis and never written to the profile)."""
    a = get_owned(db, owner_id, analysis_id)
    profile = full_profile(db, owner_id)
    state = copy.deepcopy(a.answers or {})
    previous: dict = state.get("answers", {})
    resume_only: dict = state.get("resume_answers", {})
    qs = gap.questions(a.result, profile, state)
    answers = {k: v for k, v in answers.items() if k != "custom"}
    extra = gap.custom_question(custom)
    if extra:
        qs.append(extra[0])
        answers["custom"] = extra[1]
    before = a.result.get("coverage", {}).get("score", 0)

    if save_to == "resume":
        got = gap.collect(answers, qs, {p["value"] for p in gap.places(profile)})
        yes, no = list(got["yes"].values()), got["no"]
        if not yes and not no:
            raise AppError("Answer at least one question with yes or no.", code="no_answers")
        for k, v in got["yes"].items():
            previous[k] = "resume"
            resume_only[k] = v
        for name in no:
            previous[name.lower()] = "no"
            resume_only.pop(name.lower(), None)
        a.answers = state | {"answers": previous, "resume_answers": resume_only}
        with_answers = match_profile(a.analysis, gap.overlay(profile, resume_only))["coverage"]["score"]
        record_audit(db, "jobmatch.answered", actor_id=owner_id, entity_type="job_analysis", entity_id=a.id,
                     meta={"yes": len(yes), "no": len(no), "resume_only": True})
        db.commit()
        parts = []
        if yes:
            parts.append(f"{_plural(len(yes), '“yes” answer')} will be added to the tailored resume you create — "
                         "not to your Career DNA")
        if no:
            parts.append(f"{len(no)} marked as not your experience")
        message = "; ".join(parts) + f". Coverage with these answers: {with_answers}% (Career DNA alone: {before}%)."
        return {"analysis": detail_out(db, a), "message": message, "coverage_before": before,
                "coverage_after": with_answers}

    res = gap.apply_to_profile(db, owner_id, answers, qs)
    if not res["yes"] and not res["no"]:
        db.rollback()
        raise AppError("Answer at least one question with yes or no.", code="no_answers")
    for name in res["yes"]:
        previous[name.lower()] = "yes"
        resume_only.pop(name.lower(), None)  # now in Career DNA itself
    for name in res["no"]:
        previous[name.lower()] = "no"
        resume_only.pop(name.lower(), None)
    lines = list(dict.fromkeys([*state.get("added_lines", []), *res["lines"]]))[-200:]
    a.answers = state | {"answers": previous, "resume_answers": resume_only, "added_lines": lines}
    db.flush()
    a.analysis, a.result = run_analysis(full_profile(db, owner_id), a.jd_text, a.title, a.country_code)
    after = a.result["coverage"]["score"]
    record_audit(db, "jobmatch.answered", actor_id=owner_id, entity_type="job_analysis", entity_id=a.id,
                 meta={"yes": len(res["yes"]), "no": len(res["no"]), "skills": res["skills"],
                       "achievements": res["achievements"]})
    db.commit()
    db.refresh(a)
    parts = []
    if res["yes"]:
        added = f" ({_plural(res['achievements'], 'new achievement')})" if res["achievements"] else ""
        parts.append(f"Saved {_plural(len(res['yes']), '“yes” answer')} to your Career DNA{added}")
    if res["no"]:
        parts.append(f"{len(res['no'])} marked as not your experience")
    message = "; ".join(parts) + f". Coverage {before}% → {after}%."
    return {"analysis": detail_out(db, a), "message": message, "coverage_before": before, "coverage_after": after}


def resume_job_match(db: Session, r: Resume) -> dict | None:
    """For a tailored resume: its job analysis and how much of that job this version itself covers."""
    if not r.job_analysis_id:
        return None
    a = db.get(JobAnalysis, r.job_analysis_id)
    if a is None or a.owner_id != r.owner_id or not (a.analysis or {}).get("requirements"):
        return None
    return {"analysis_id": a.id, "title": a.title, "company": a.company,
            "coverage": content_coverage(a.analysis, r.content),
            "profile_coverage": (a.result or {}).get("coverage", {}).get("score", 0)}


# ---------------------------------------------------------------- tailoring
def tailor(db: Session, owner_id: uuid.UUID, analysis_id: uuid.UUID, *, accepted: list[str],
           template_slug: str, title: str, use_answers: bool = True) -> dict:
    """Create a NEW resume from Career DNA and apply only the accepted suggestions. Career DNA is untouched.

    With ``use_answers``, answers the user gave for this resume only are added to this version (and kept on it, so
    "Refresh from Career DNA" re-applies them); they are never written to the profile.
    """
    a = get_owned(db, owner_id, analysis_id)
    state = a.answers or {}
    resume_only = gap.sanitize_list(list((state.get("resume_answers") or {}).values())) if use_answers else []
    profile = full_profile(db, owner_id)
    tailored = gap.overlay(profile, resume_only)
    default_title = " – ".join(x for x in (a.title, a.company) if x) or "Tailored resume"
    r = resumes.create_from_profile(db, owner_id, ResumeCreate(
        title=(title or default_title)[:200], target_role=a.title[:200], target_country=a.country_code,
        template_slug=template_slug,
    ), profile=tailored)
    suggestions = a.result.get("suggestions", [])
    # Achievements added from job-match answers stay last in their role when bullets are ordered by relevance.
    keep_last = gap.answer_lines(profile, tailored, state.get("added_lines", []))
    content, applied = apply_suggestions(r.content, suggestions, set(accepted), keep_last)
    r.content = ResumeContent.model_validate(content).model_dump()
    r.job_analysis_id = a.id
    r.job_answers = resume_only
    r.lock_version += 1
    note = f"; {_plural(len(resume_only), 'resume-only answer')}" if resume_only else ""
    resumes._snapshot(db, r, "tailored", f"Tailored to {default_title} ({len(applied)} suggestions applied{note})",
                      source_ref=str(a.id))
    a.resume_id = r.id
    record_audit(db, "resume.tailored", actor_id=owner_id, entity_type="resume", entity_id=r.id,
                 meta={"analysis_id": str(a.id), "applied": len(applied), "resume_only_answers": len(resume_only)})
    db.commit()
    return {"resume_id": r.id, "applied": applied, "answers_used": len(resume_only),
            "coverage": content_coverage(a.analysis, r.content),
            "profile_coverage": a.result.get("coverage", {}).get("score", 0)}


def export_analyses_json(db: Session, owner_id: uuid.UUID) -> list[dict]:
    return [{"title": a.title, "company": a.company, "country_code": a.country_code, "jd_text": a.jd_text,
             "source_url": a.source_url, "created_at": a.created_at.isoformat(),
             "coverage": analysis_out(a, False)["coverage"]}
            for a in list_analyses(db, owner_id)]
