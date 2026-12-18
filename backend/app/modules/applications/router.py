from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import NotFound
from app.modules.applications.models import Application
from app.modules.identity.deps import current_user
from app.modules.identity.models import User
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
    job_description: str
    notes: str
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
    a = Application(owner_id=user.id, **body.model_dump() | {"country_code": body.country_code.upper()})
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
    for k, v in data.items():
        if v is not None or k == "resume_id":
            setattr(a, k, v.upper() if k == "country_code" and v else v)
    db.commit()
    return a


@router.delete("/{app_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(app_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_owned(db, user.id, app_id))
    db.commit()
