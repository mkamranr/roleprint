# NOTE: no `from __future__ import annotations`; FastAPI needs real annotations for body params.
import re
import uuid
from typing import Literal, Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import RateLimited
from app.core.security import rate_limiter
from app.modules.identity.deps import current_user
from app.modules.identity.models import User
from app.modules.jobmatch import service
from app.modules.jobmatch.answers import MAX_DETAIL

router = APIRouter(prefix="/job-match", tags=["job-match"])


class AnalyzeIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    jd_text: str = Field(default="", max_length=20000)
    title: str = Field(default="", max_length=200)
    company: str = Field(default="", max_length=200)
    country_code: str = Field(default="", max_length=2)
    application_id: uuid.UUID | None = None
    source_url: str = Field(default="", max_length=500)

    @field_validator("source_url")
    @classmethod
    def _http_only(cls, v: str) -> str:
        # Shown as a link on the analysis and the application, never fetched; only web links are accepted.
        if v and not re.match(r"^https?://[^\s/$.?#][^\s]*$", v, re.I):
            raise ValueError("Use a web link starting with http:// or https://")
        return v


class TailorIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    accepted: list[str] = Field(default_factory=list, max_length=200)
    template_slug: str = Field(default="meridian", max_length=60)
    title: str = Field(default="", max_length=200)
    use_answers: bool = True


class AnswerIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    answer: Literal["yes", "no", ""] = ""
    where: str = Field(default="skills", max_length=60)
    detail: str = Field(default="", max_length=MAX_DETAIL)


class CustomIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    skill: str = Field(default="", max_length=80)
    where: str = Field(default="skills", max_length=60)
    detail: str = Field(default="", max_length=MAX_DETAIL)


class AnswersIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    save_to: Literal["profile", "resume"] = "profile"
    answers: dict[str, AnswerIn] = Field(default_factory=dict, max_length=40)
    custom: Optional[CustomIn] = None


@router.post("/analyze", status_code=status.HTTP_201_CREATED)
def analyze(body: AnalyzeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not rate_limiter.hit(f"jobmatch:{user.id}", 30):
        raise RateLimited("Too many analyses in a short time. Please wait a minute.")
    a = service.create_analysis(db, user.id, jd_text=body.jd_text, title=body.title, company=body.company,
                                country_code=body.country_code, application_id=body.application_id,
                                source_url=body.source_url)
    return service.detail_out(db, a)


@router.get("")
def list_analyses(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [service.analysis_out(a, detail=False) for a in service.list_analyses(db, user.id)]


@router.get("/{analysis_id}")
def get_analysis(analysis_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.detail_out(db, service.get_owned(db, user.id, analysis_id))


@router.post("/{analysis_id}/refresh")
def refresh_analysis(analysis_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.detail_out(db, service.refresh(db, user.id, analysis_id))


@router.post("/{analysis_id}/answers")
def answer_questions(analysis_id: uuid.UUID, body: AnswersIn, user: User = Depends(current_user),
                     db: Session = Depends(get_db)):
    """"Do you have this experience?" answers: saved to Career DNA, or kept for one tailored resume only."""
    if not rate_limiter.hit(f"jobmatch-answers:{user.id}", 20):
        raise RateLimited("Too many answers in a short time. Please wait a minute.")
    return service.answer(db, user.id, analysis_id, save_to=body.save_to,
                          answers={k: v.model_dump() for k, v in body.answers.items()},
                          custom=body.custom.model_dump() if body.custom else None)


@router.post("/{analysis_id}/tailor", status_code=status.HTTP_201_CREATED)
def tailor(analysis_id: uuid.UUID, body: TailorIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.tailor(db, user.id, analysis_id, accepted=body.accepted, template_slug=body.template_slug,
                          title=body.title, use_answers=body.use_answers)


@router.delete("/{analysis_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_analysis(analysis_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    service.delete(db, user.id, analysis_id)
