# NOTE: no `from __future__ import annotations`; FastAPI needs real annotations for body params.
import uuid

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import RateLimited
from app.core.security import rate_limiter
from app.modules.identity.deps import current_user
from app.modules.identity.models import User
from app.modules.jobmatch import service

router = APIRouter(prefix="/job-match", tags=["job-match"])


class AnalyzeIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    jd_text: str = Field(default="", max_length=20000)
    title: str = Field(default="", max_length=200)
    company: str = Field(default="", max_length=200)
    country_code: str = Field(default="", max_length=2)
    application_id: uuid.UUID | None = None


class TailorIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    accepted: list[str] = Field(default_factory=list, max_length=200)
    template_slug: str = Field(default="meridian", max_length=60)
    title: str = Field(default="", max_length=200)


@router.post("/analyze", status_code=status.HTTP_201_CREATED)
def analyze(body: AnalyzeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not rate_limiter.hit(f"jobmatch:{user.id}", 30):
        raise RateLimited("Too many analyses in a short time. Please wait a minute.")
    a = service.create_analysis(db, user.id, jd_text=body.jd_text, title=body.title, company=body.company,
                                country_code=body.country_code, application_id=body.application_id)
    return service.analysis_out(a)


@router.get("")
def list_analyses(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [service.analysis_out(a, detail=False) for a in service.list_analyses(db, user.id)]


@router.get("/{analysis_id}")
def get_analysis(analysis_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.analysis_out(service.get_owned(db, user.id, analysis_id))


@router.post("/{analysis_id}/refresh")
def refresh_analysis(analysis_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.analysis_out(service.refresh(db, user.id, analysis_id))


@router.post("/{analysis_id}/tailor", status_code=status.HTTP_201_CREATED)
def tailor(analysis_id: uuid.UUID, body: TailorIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.tailor(db, user.id, analysis_id, accepted=body.accepted, template_slug=body.template_slug,
                          title=body.title)


@router.delete("/{analysis_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_analysis(analysis_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    service.delete(db, user.id, analysis_id)
