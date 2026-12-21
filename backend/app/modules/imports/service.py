"""Legacy resume import: intake -> private storage -> conservative parse -> user review -> confirm."""
from __future__ import annotations

import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AppError, NotFound, RateLimited
from app.core.security import rate_limiter
from app.modules.audit.models import record_audit
from app.modules.documents import storage
from app.modules.imports.intake import ImportRejected, inspect_upload
from app.modules.imports.models import ResumeImport
from app.modules.imports.parser import parse_resume_text
from app.modules.profiles import schemas as ps
from app.modules.profiles import service as profiles


def _display_name(filename: str | None) -> str:
    name = (filename or "resume").replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    return name[:200] or "resume"


def import_out(i: ResumeImport, detail: bool = False) -> dict:
    out = {
        "id": i.id, "status": i.status, "kind": i.kind, "filename": i.display_filename,
        "size_bytes": i.size_bytes, "page_count": i.page_count, "created_at": i.created_at,
        "updated_at": i.updated_at,
    }
    if detail:
        out["parsed"] = i.parsed
        out["extracted_text"] = i.extracted_text
    return out


def create_import(db: Session, owner_id: uuid.UUID, filename: str | None, data: bytes) -> ResumeImport:
    if not rate_limiter.hit(f"import:{owner_id}", get_settings().import_rate_per_minute):
        raise RateLimited("Too many imports in a short time. Please wait a minute and try again.")
    try:
        intake = inspect_upload(data)
    except ImportRejected as e:
        record_audit(db, "import.rejected", actor_id=owner_id, entity_type="import", meta={"reason": e.code})
        db.commit()
        raise
    key = storage.put("uploads", owner_id, intake.kind, data)
    try:
        parsed = parse_resume_text(intake.text)
    except Exception:  # parser bugs must never lose the upload or leak a stack trace
        storage.delete(key)
        raise AppError("We couldn't analyse this file. You can still add your details manually.", code="parse_failed")
    imp = ResumeImport(
        owner_id=owner_id, status="parsed", kind=intake.kind, storage_key=key,
        display_filename=_display_name(filename), size_bytes=len(data), page_count=intake.page_count,
        extracted_text=intake.text, parsed=parsed,
    )
    db.add(imp)
    db.flush()
    record_audit(db, "import.created", actor_id=owner_id, entity_type="import", entity_id=imp.id,
                 meta={"kind": intake.kind, "size": len(data)})
    db.commit()
    db.refresh(imp)
    return imp


def get_owned(db: Session, owner_id: uuid.UUID, import_id: uuid.UUID) -> ResumeImport:
    imp = db.get(ResumeImport, import_id)
    if imp is None or imp.owner_id != owner_id:
        raise NotFound("Import not found.")
    return imp


def list_imports(db: Session, owner_id: uuid.UUID) -> list[ResumeImport]:
    return list(db.scalars(
        select(ResumeImport).where(ResumeImport.owner_id == owner_id).order_by(ResumeImport.created_at.desc())
    ))


def confirm(db: Session, owner_id: uuid.UUID, import_id: uuid.UUID, mode: str, data: ps.ProfileImportIn) -> dict:
    imp = get_owned(db, owner_id, import_id)
    if imp.status != "parsed":
        raise AppError("This import has already been completed.", code="import_closed", status_code=409)
    if mode == "replace":
        profiles.import_profile_json(db, owner_id, data)
        summary = {"mode": "replace"}
    else:
        summary = {"mode": "merge", **profiles.merge_profile_json(db, owner_id, data)}
    imp.status = "confirmed"
    record_audit(db, "import.confirmed", actor_id=owner_id, entity_type="import", entity_id=imp.id,
                 meta={"mode": mode})
    db.commit()
    return summary


def delete_import(db: Session, owner_id: uuid.UUID, import_id: uuid.UUID) -> None:
    imp = get_owned(db, owner_id, import_id)
    if imp.storage_key:
        storage.delete(imp.storage_key)
    db.delete(imp)
    record_audit(db, "import.deleted", actor_id=owner_id, entity_type="import", entity_id=import_id)
    db.commit()


def export_imports_json(db: Session, owner_id: uuid.UUID) -> list[dict]:
    return [
        {"filename": i.display_filename, "kind": i.kind, "status": i.status, "created_at": i.created_at.isoformat(),
         "extracted_text": i.extracted_text}
        for i in list_imports(db, owner_id)
    ]
