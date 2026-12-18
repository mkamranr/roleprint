from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.templates.catalog import ATS_NOTES, TEMPLATES
from app.modules.templates.models import Template


def sync_templates(db: Session) -> None:
    """Upsert code-defined templates into the database. Keeps admin activation state."""
    existing = {t.slug: t for t in db.scalars(select(Template))}
    for t in TEMPLATES:
        row = existing.get(t["slug"])
        if row is None:
            row = Template(slug=t["slug"])
            db.add(row)
        row.name = t["name"]
        row.category = t["category"]
        row.ats_level = t["ats_level"]
        row.version = t["version"]
        row.description = t["description"]
        row.config = t
    db.commit()


def list_templates(db: Session) -> list[dict]:
    active = {t.slug for t in db.scalars(select(Template).where(Template.is_active.is_(True)))}
    out = []
    for t in TEMPLATES:
        if active and t["slug"] not in active:
            continue
        out.append(t | {"ats_note": ATS_NOTES[t["ats_level"]]})
    return out
