# NOTE: no `from __future__ import annotations`; FastAPI needs real annotations for body params.
import uuid
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.coverletters import render, service
from app.modules.coverletters.schemas import CoverLetterCreate, CoverLetterPatch
from app.modules.identity.deps import current_user
from app.modules.identity.models import User

router = APIRouter(prefix="/cover-letters", tags=["cover-letters"])


@router.get("")
def list_letters(application_id: Optional[uuid.UUID] = None, user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    return [service.letter_out(c, detail=False) for c in service.list_letters(db, user.id, application_id)]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_letter(body: CoverLetterCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.letter_out(service.create(db, user.id, body))


@router.get("/{letter_id}")
def get_letter(letter_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.letter_out(service.get_owned(db, user.id, letter_id))


@router.patch("/{letter_id}")
def patch_letter(letter_id: uuid.UUID, body: CoverLetterPatch, user: User = Depends(current_user),
                 db: Session = Depends(get_db)):
    return service.letter_out(service.update(db, user.id, letter_id, body))


@router.delete("/{letter_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_letter(letter_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    service.delete(db, user.id, letter_id)


@router.get("/{letter_id}/plain-text", response_class=PlainTextResponse)
def plain_text(letter_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return render.plain_text(service.get_owned(db, user.id, letter_id).content)


@router.post("/{letter_id}/export/{fmt}")
def export_letter(letter_id: uuid.UUID, fmt: Literal["pdf", "docx"], user: User = Depends(current_user),
                  db: Session = Depends(get_db)):
    """Render on demand and stream the file back. Cover letters are small, so nothing is stored server-side."""
    data, filename = service.export(db, user.id, letter_id, fmt)
    return Response(content=data, media_type=service.MIME[fmt], headers={
        "Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store",
    })
