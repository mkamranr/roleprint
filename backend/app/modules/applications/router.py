from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AppError, NotFound
from app.modules.applications.models import Application
from app.modules.identity.deps import current_user
from app.modules.identity.models import User
from app.modules.resumes import service as resumes
from app.modules.resumes.models import ResumeVersion
from app.modules.resumes.service import get_owned as get_owned_resume

router = APIRouter(prefix="/applications", tags=["applications"])

_STATUS = r"^(planned|applied|in_review|shortlisted|interview|offer|rejected|archived)$"
_DAY = r"^(\d{4}-\d{2}-\d{2})?$"


class ApplicationIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    company: str = Field(min_length=1, max_length=200)
    role: str = Field(min_length=1, max_length=200)
    country_code: str = Field(default="", max_length=2)
    status: str = Field(default="planned", pattern=_STATUS)
    applied_on: str = Field(default="", pattern=_DAY)
    resume_id: uuid.UUID | None = None
    job_description: str = Field(default="", max_length=20000)
    notes: str = Field(default="", max_length=5000)


class ApplicationPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    company: str | None = Field(default=None, min_length=1, max_length=200)
    role: str | None = Field(default=None, min_length=1, max_length=200)
    country_code: str | None = Field(default=None, max_length=2)
    status: str | None = Field(default=None, pattern=_STATUS)
    applied_on: str | None = Field(default=None, pattern=_DAY)
    resume_id: uuid.UUID | None = None
    job_description: str | None = Field(default=None, max_length=20000)
    notes: str | None = Field(default=None, max_length=5000)


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    company: str
    role: str
    country_code: str
    status: str
    applied_on: str
    resume_id: uuid.UUID | None
    resume_version_id: uuid.UUID | None
    job_description: str
    notes: str
    status_history: list[dict]
    created_at: datetime
    updated_at: datetime


def _owned(db: Session, owner_id: uuid.UUID, app_id: uuid.UUID) -> Application:
    a = db.get(Application, app_id)
    if a is None or a.owner_id != owner_id:
        raise NotFound("Application not found.")
    return a


@router.get("", response_model=list[ApplicationOut])
def list_applications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return list(db.scalars(
        select(Application).where(Application.owner_id == user.id).order_by(Application.updated_at.desc())
    ))


@router.post("", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def create_application(body: ApplicationIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.resume_id:
        get_owned_resume(db, user.id, body.resume_id)  # ownership check
    a = Application(owner_id=user.id, **body.model_dump() | {"country_code": body.country_code.upper()},
                    status_history=[_event(body.status)])
    db.add(a)
    db.commit()
    return a


@router.patch("/{app_id}", response_model=ApplicationOut)
def patch_application(
    app_id: uuid.UUID, body: ApplicationPatch, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    a = _owned(db, user.id, app_id)
    data = body.model_dump(exclude_unset=True)
    if data.get("resume_id"):
        get_owned_resume(db, user.id, data["resume_id"])
    if data.get("status") and data["status"] != a.status:
        a.status_history = [*(a.status_history or []), _event(data["status"])][-50:]
    if "resume_id" in data and data["resume_id"] != a.resume_id:
        a.resume_version_id = None  # a pinned version always belongs to the linked resume
    for k, v in data.items():
        if v is not None or k == "resume_id":
            setattr(a, k, v.upper() if k == "country_code" and v else v)
    db.commit()
    return a


def _event(status_value: str) -> dict:
    return {"status": status_value, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def _version_out(v: ResumeVersion | None) -> dict | None:
    if v is None:
        return None
    return {"id": v.id, "version_no": v.version_no, "source_type": v.source_type, "summary": v.change_summary,
            "template_slug": v.template_slug, "created_at": v.created_at}


@router.get("/{app_id}/pack")
def application_pack(app_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Everything sent or prepared for one application (spec §2.7)."""
    from app.modules.countries.catalog import get_pack, summary
    from app.modules.coverletters.service import letter_out, list_letters
    from app.modules.jobmatch.models import JobAnalysis
    from app.modules.jobmatch.service import analysis_out

    a = _owned(db, user.id, app_id)
    resume = db.get(resumes.Resume, a.resume_id) if a.resume_id else None
    version = db.get(ResumeVersion, a.resume_version_id) if a.resume_version_id else None
    changed = bool(resume and version and (version.content != resume.content or version.template_slug != resume.template_slug))
    analyses = list(db.scalars(select(JobAnalysis).where(JobAnalysis.owner_id == user.id, JobAnalysis.application_id == a.id)
                               .order_by(JobAnalysis.created_at.desc())))
    pack = get_pack(a.country_code)
    return {
        "application": ApplicationOut.model_validate(a).model_dump(),
        "resume": resumes.summary_out(resume) if resume else None,
        "resume_version": _version_out(version),
        "resume_changed_since_pin": changed,
        "cover_letters": [letter_out(c, detail=False) for c in list_letters(db, user.id, a.id)],
        "analyses": [analysis_out(x, detail=False) | {
            "gaps": [r["text"] for r in (x.result or {}).get("requirements", []) if r["status"] == "gap"][:10],
        } for x in analyses],
        "country": summary(pack) if pack else None,
    }


@router.post("/{app_id}/pin-version")
def pin_version(app_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Record the exact resume version used for this application (creates a snapshot if the resume changed)."""
    a = _owned(db, user.id, app_id)
    if not a.resume_id:
        raise AppError("Link a resume to this application first.", code="no_resume")
    r = get_owned_resume(db, user.id, a.resume_id)
    v = resumes.ensure_snapshot_for_export(db, r)
    a.resume_version_id = v.id
    db.commit()
    return _version_out(v)


@router.delete("/{app_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(app_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_owned(db, user.id, app_id))
    db.commit()
