# NOTE: no `from __future__ import annotations`; FastAPI needs real annotations for body params.
import uuid
from typing import Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import RateLimited
from app.core.security import rate_limiter
from app.modules.countries.catalog import get_pack
from app.modules.documents.document_model import build_document
from app.modules.documents.render_docx import render_docx
from app.modules.documents.render_pdf import render_pdf
from app.modules.documents.validate import validate_export
from app.modules.identity.deps import current_user
from app.modules.identity.models import User
from app.modules.jobmatch import service as jobmatch
from app.modules.profiles.service import full_profile
from app.modules.quality.checks import run_checks
from app.modules.resumes import service as resumes
from app.modules.templates.catalog import get_template

router = APIRouter(prefix="/resumes/{resume_id}/quality", tags=["quality"])


class ExtractionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    format: Literal["pdf", "docx"] = "pdf"


@router.get("")
def quality(resume_id: uuid.UUID, job_analysis_id: Optional[uuid.UUID] = None,
            user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Content checks on the current (autosaved) resume. Optionally compare with a saved job analysis."""
    r = resumes.get_owned(db, user.id, resume_id)
    job = None
    if job_analysis_id:
        a = jobmatch.get_owned(db, user.id, job_analysis_id)
        job = (a.analysis, a.result)
    return run_checks(r.content, get_template(r.template_slug), pack=get_pack(r.target_country),
                      profile=full_profile(db, user.id), job=job)


@router.post("/extraction")
def extraction(resume_id: uuid.UUID, body: ExtractionIn, user: User = Depends(current_user),
               db: Session = Depends(get_db)):
    """Render the current resume in memory (nothing is stored) and re-extract its text (QA-05/06/09)."""
    if not rate_limiter.hit(f"extraction:{user.id}", 10):
        raise RateLimited("Too many extraction checks in a short time. Please wait a minute.")
    r = resumes.get_owned(db, user.id, resume_id)
    doc = build_document(r.content, get_template(r.template_slug), r.style)
    data = render_pdf(doc, country=r.target_country) if body.format == "pdf" else render_docx(doc, country=r.target_country)
    result = validate_export(doc, data, body.format)
    return result | {"format": body.format, "template_slug": r.template_slug}
