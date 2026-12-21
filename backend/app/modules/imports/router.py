# NOTE: no `from __future__ import annotations` here; FastAPI needs real annotations for body params.
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, File, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.modules.identity.deps import current_user
from app.modules.identity.models import User
from app.modules.imports import service
from app.modules.imports.intake import ImportRejected
from app.modules.profiles.schemas import ProfileImportIn

router = APIRouter(prefix="/imports", tags=["imports"])


class ReviewedProfileIn(ProfileImportIn):
    """Career DNA payload assembled from the user's reviewed import candidates."""

    model_config = ConfigDict(extra="forbid")
    format: str = Field(default="roleprint.profile.v1", pattern=r"^roleprint\.profile\.v1$")


class ImportConfirmIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["merge", "replace"] = "merge"
    data: ReviewedProfileIn


@router.post("", status_code=status.HTTP_201_CREATED)
async def upload(file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    limit = get_settings().max_upload_mb * 1024 * 1024
    data = await file.read(limit + 1)  # bounded read: never buffer more than the limit
    if len(data) > limit:
        raise ImportRejected("too_large", mb=get_settings().max_upload_mb)
    imp = service.create_import(db, user.id, file.filename, data)
    return service.import_out(imp, detail=True)


@router.get("")
def list_imports(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [service.import_out(i) for i in service.list_imports(db, user.id)]


@router.get("/{import_id}")
def get_import(import_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return service.import_out(service.get_owned(db, user.id, import_id), detail=True)


@router.post("/{import_id}/confirm")
def confirm_import(
    import_id: uuid.UUID, body: ImportConfirmIn, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    return service.confirm(db, user.id, import_id, body.mode, body.data)


@router.delete("/{import_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_import(import_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)):
    service.delete_import(db, user.id, import_id)
