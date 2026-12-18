from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, status
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import NotFound
from app.modules.documents import service, storage
from app.modules.identity.deps import current_user
from app.modules.identity.models import User

router = APIRouter(tags=["exports"])


class ExportIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    format: Literal["pdf", "docx"]


@router.post("/resumes/{resume_id}/export", status_code=status.HTTP_201_CREATED)
def export_resume(
    resume_id: uuid.UUID, body: ExportIn, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    return service.export_out(service.export_resume(db, user.id, resume_id, body.format))


@router.get("/resumes/{resume_id}/exports")
def list_exports(resume_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [service.export_out(e) for e in service.list_exports(db, user.id, resume_id)]


@router.get("/resumes/{resume_id}/plain-text", response_class=PlainTextResponse)
def plain_text(resume_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.plain_text(db, user.id, resume_id)


@router.get("/exports/{export_id}/download")
def download(export_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    e = service.get_export(db, user.id, export_id)
    path = storage.path_for(e.storage_key)
    if not path.is_file():
        raise NotFound("This export file is no longer available. Please export again.")
    return FileResponse(
        path, media_type=service.MIME[e.format], filename=e.filename,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )
