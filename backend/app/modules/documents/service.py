"""Export pipeline (spec §11.4): snapshot -> semantic model -> render -> re-extract/validate -> store."""
from __future__ import annotations

import hashlib
import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFound
from app.core.security import rate_limiter
from app.core.exceptions import RateLimited
from app.modules.audit.models import record_audit
from app.modules.documents import storage
from app.modules.documents.document_model import build_document, document_plain_text
from app.modules.documents.models import Export
from app.modules.documents.render_docx import render_docx
from app.modules.documents.render_pdf import render_pdf
from app.modules.documents.validate import validate_export
from app.modules.resumes import service as resumes
from app.modules.templates.catalog import get_template

MIME = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _filename(name: str, title: str, fmt: str) -> str:
    base = f"{name} {title}".strip() or "resume"
    base = re.sub(r"[^A-Za-z0-9 _.-]+", "", base).strip().replace(" ", "_")[:80] or "resume"
    return f"{base}.{fmt}"


def export_out(e: Export) -> dict:
    return {
        "id": e.id, "resume_id": e.resume_id, "version_id": e.version_id, "format": e.format,
        "filename": e.filename, "size_bytes": e.size_bytes, "created_at": e.created_at,
        "validation": e.validation, "download_url": f"/api/v1/exports/{e.id}/download",
    }


def export_resume(db: Session, owner_id: uuid.UUID, resume_id: uuid.UUID, fmt: str) -> Export:
    if not rate_limiter.hit(f"export:{owner_id}", 20):
        raise RateLimited("Too many exports in a short time. Please wait a minute.")
    r = resumes.get_owned(db, owner_id, resume_id)
    version = resumes.ensure_snapshot_for_export(db, r)
    template = get_template(version.template_slug)
    doc = build_document(version.content, template, version.style)
    data = render_pdf(doc, country=version.target_country) if fmt == "pdf" else render_docx(doc, country=version.target_country)
    validation = validate_export(doc, data, fmt)
    key = storage.put("exports", owner_id, fmt, data)
    e = Export(
        owner_id=owner_id, resume_id=r.id, version_id=version.id, format=fmt, storage_key=key,
        filename=_filename(doc.name, r.title, fmt), size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(), validation=validation | {"version_no": version.version_no},
    )
    db.add(e)
    record_audit(db, "resume.exported", actor_id=owner_id, entity_type="resume", entity_id=r.id,
                 meta={"format": fmt, "version_no": version.version_no, "template": version.template_slug})
    db.commit()
    return e


def get_export(db: Session, owner_id: uuid.UUID, export_id: uuid.UUID) -> Export:
    e = db.get(Export, export_id)
    if e is None or e.owner_id != owner_id:
        raise NotFound("Export not found.")
    return e


def list_exports(db: Session, owner_id: uuid.UUID, resume_id: uuid.UUID) -> list[Export]:
    resumes.get_owned(db, owner_id, resume_id)
    return list(
        db.scalars(
            select(Export)
            .where(Export.owner_id == owner_id, Export.resume_id == resume_id)
            .order_by(Export.created_at.desc())
            .limit(20)
        )
    )


def plain_text(db: Session, owner_id: uuid.UUID, resume_id: uuid.UUID) -> str:
    r = resumes.get_owned(db, owner_id, resume_id)
    return document_plain_text(build_document(r.content, get_template(r.template_slug), r.style))


def delete_user_files(owner_id: uuid.UUID) -> None:
    storage.delete_owner(owner_id)
