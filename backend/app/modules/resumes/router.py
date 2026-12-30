from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.identity.deps import current_user
from app.modules.identity.models import User
from app.modules.resumes import service
from app.modules.resumes.schemas import (
    DuplicateIn,
    ResumeCreate,
    ResumeOut,
    ResumePatch,
    ResumeSummaryOut,
    VersionCreate,
    VersionDetailOut,
    VersionOut,
)

router = APIRouter(prefix="/resumes", tags=["resumes"])


class LockIn(BaseModel):
    lock_version: int = Field(ge=1)


def _out(db: Session, r) -> dict:
    """A resume plus, for tailored resumes, how much of their job description this version covers."""
    from app.modules.jobmatch.service import resume_job_match

    return service.resume_out(r) | {"job_match": resume_job_match(db, r)}


@router.get("", response_model=list[ResumeSummaryOut])
def list_resumes(
    status_filter: str | None = Query(default=None, alias="status", pattern="^(active|archived)$"),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    return [service.summary_out(r) for r in service.list_resumes(db, user.id, status_filter)]


@router.post("", response_model=ResumeOut, status_code=status.HTTP_201_CREATED)
def create_resume(body: ResumeCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.resume_out(service.create_from_profile(db, user.id, body))


@router.get("/{resume_id}", response_model=ResumeOut)
def get_resume(resume_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _out(db, service.get_owned(db, user.id, resume_id))


@router.patch("/{resume_id}", response_model=ResumeOut)
def patch_resume(
    resume_id: uuid.UUID, body: ResumePatch, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    return _out(db, service.update(db, user.id, resume_id, body))


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(resume_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    service.delete(db, user.id, resume_id)


@router.post("/{resume_id}/duplicate", response_model=ResumeOut, status_code=status.HTTP_201_CREATED)
def duplicate_resume(
    resume_id: uuid.UUID, body: DuplicateIn, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    return service.resume_out(service.duplicate(db, user.id, resume_id, body.title))


@router.post("/{resume_id}/refresh-from-profile", response_model=ResumeOut)
def refresh_from_profile(
    resume_id: uuid.UUID, body: LockIn, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    return _out(db, service.refresh_from_profile(db, user.id, resume_id, body.lock_version))


@router.get("/{resume_id}/versions", response_model=list[VersionOut])
def list_versions(resume_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [service.version_out(v) for v in service.list_versions(db, user.id, resume_id)]


@router.post("/{resume_id}/versions", response_model=VersionOut, status_code=status.HTTP_201_CREATED)
def create_version(
    resume_id: uuid.UUID, body: VersionCreate, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    return service.version_out(service.create_version(db, user.id, resume_id, body.change_summary))


@router.get("/{resume_id}/versions/compare")
def compare_versions(
    resume_id: uuid.UUID,
    a: uuid.UUID,
    b: uuid.UUID,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    return service.compare_versions(db, user.id, resume_id, a, b)


@router.get("/{resume_id}/versions/{version_id}", response_model=VersionDetailOut)
def get_version(
    resume_id: uuid.UUID, version_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    return service.version_out(service.get_version(db, user.id, resume_id, version_id), detail=True)


@router.post("/{resume_id}/versions/{version_id}/restore", response_model=ResumeOut)
def restore_version(
    resume_id: uuid.UUID, version_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    return service.resume_out(service.restore_version(db, user.id, resume_id, version_id))
