"""Career DNA service. Every query is scoped to the owner."""
from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, NotFound
from app.modules.audit.models import record_audit
from app.modules.profiles import models as m
from app.modules.profiles import schemas as s


@dataclass(frozen=True)
class EntryKind:
    key: str
    model: type
    schema: type[BaseModel]
    label: str


KINDS: dict[str, EntryKind] = {
    k.key: k
    for k in [
        EntryKind("experiences", m.Experience, s.ExperienceIn, "Experience"),
        EntryKind("education", m.Education, s.EducationIn, "Education"),
        EntryKind("projects", m.Project, s.ProjectIn, "Project"),
        EntryKind("skills", m.Skill, s.SkillIn, "Skill"),
        EntryKind("certifications", m.Certification, s.CertificationIn, "Certification"),
        EntryKind("languages", m.Language, s.LanguageIn, "Language"),
        EntryKind("awards", m.Award, s.AwardIn, "Award"),
        EntryKind("publications", m.Publication, s.PublicationIn, "Publication"),
        EntryKind("volunteering", m.Volunteering, s.VolunteeringIn, "Volunteering"),
    ]
}

_PROFILE_FIELDS = ("full_name", "headline", "summary", "email", "phone", "location", "website", "linkedin", "github", "links")
_SKIP_COLS = {"owner_id", "created_at", "updated_at"}


# ---------------------------------------------------------------- serialization
def _row(obj) -> dict:
    out = {}
    for col in obj.__table__.columns:
        if col.key in _SKIP_COLS:
            continue
        v = getattr(obj, col.key)
        out[col.key] = str(v) if isinstance(v, uuid.UUID) else v
    if isinstance(obj, m.Experience):
        out["bullets"] = [
            {"id": str(b.id), "text": b.text, "evidence_note": b.evidence_note, "metric": b.metric}
            for b in obj.bullets
        ]
    if isinstance(obj, m.Skill):
        out["evidence_experience_ids"] = [str(e.experience_id) for e in obj.evidence if e.experience_id]
        out["evidence_project_ids"] = [str(e.project_id) for e in obj.evidence if e.project_id]
    return out


def _profile_row(p: m.CareerProfile) -> dict:
    return {f: getattr(p, f) for f in _PROFILE_FIELDS} | {"updated_at": p.updated_at.isoformat()}


# ---------------------------------------------------------------- profile
def get_or_create_profile(db: Session, owner_id: uuid.UUID) -> m.CareerProfile:
    p = db.scalar(select(m.CareerProfile).where(m.CareerProfile.owner_id == owner_id))
    if p is None:
        from app.modules.identity.models import User

        user = db.get(User, owner_id)
        p = m.CareerProfile(
            owner_id=owner_id,
            full_name=user.full_name if user else "",
            email=user.email if user else "",
        )
        db.add(p)
        db.commit()
    return p


def list_entries(db: Session, owner_id: uuid.UUID, kind: EntryKind) -> list:
    return list(
        db.scalars(
            select(kind.model)
            .where(kind.model.owner_id == owner_id)
            .order_by(kind.model.sort_order, kind.model.created_at)
        )
    )


def full_profile(db: Session, owner_id: uuid.UUID) -> dict:
    p = get_or_create_profile(db, owner_id)
    data: dict = {"profile": _profile_row(p)}
    for key, kind in KINDS.items():
        data[key] = [_row(e) for e in list_entries(db, owner_id, kind)]
    data["completeness"] = completeness(data)
    return data


def patch_profile(db: Session, owner_id: uuid.UUID, body: s.ProfilePatch) -> dict:
    p = get_or_create_profile(db, owner_id)
    for k, v in body.model_dump(exclude_unset=True).items():
        if v is not None:
            setattr(p, k, v)
    db.commit()
    return full_profile(db, owner_id)


# ---------------------------------------------------------------- entries
def _get_owned(db: Session, owner_id: uuid.UUID, kind: EntryKind, entry_id: uuid.UUID):
    obj = db.get(kind.model, entry_id)
    if obj is None or obj.owner_id != owner_id:
        raise NotFound(f"{kind.label} not found.")
    return obj


def _owned_ids(db: Session, owner_id: uuid.UUID, model, ids: list[uuid.UUID]) -> set[uuid.UUID]:
    if not ids:
        return set()
    return set(db.scalars(select(model.id).where(model.owner_id == owner_id, model.id.in_(ids))))


def _apply(db: Session, owner_id: uuid.UUID, obj, body: BaseModel) -> None:
    data = body.model_dump()
    bullets = data.pop("bullets", None)
    exp_ids = data.pop("evidence_experience_ids", None)
    proj_ids = data.pop("evidence_project_ids", None)
    for k, v in data.items():
        setattr(obj, k, v)
    if bullets is not None:
        obj.bullets = [
            m.ExperienceBullet(text=b["text"], evidence_note=b["evidence_note"], metric=b["metric"], sort_order=i)
            for i, b in enumerate(bullets)
        ]
    if exp_ids is not None or proj_ids is not None:
        # Only allow evidence links to the caller's own entries.
        valid_exp = _owned_ids(db, owner_id, m.Experience, exp_ids or [])
        valid_proj = _owned_ids(db, owner_id, m.Project, proj_ids or [])
        obj.evidence = [m.SkillEvidence(experience_id=i) for i in valid_exp] + [
            m.SkillEvidence(project_id=i) for i in valid_proj
        ]


def create_entry(db: Session, owner_id: uuid.UUID, kind: EntryKind, body: BaseModel) -> dict:
    get_or_create_profile(db, owner_id)
    max_order = db.scalar(select(func.max(kind.model.sort_order)).where(kind.model.owner_id == owner_id))
    obj = kind.model(owner_id=owner_id, sort_order=(max_order or 0) + 1 if max_order is not None else 0)
    _apply(db, owner_id, obj, body)
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return _row(obj)


def update_entry(db: Session, owner_id: uuid.UUID, kind: EntryKind, entry_id: uuid.UUID, body: BaseModel) -> dict:
    obj = _get_owned(db, owner_id, kind, entry_id)
    _apply(db, owner_id, obj, body)
    db.commit()
    db.refresh(obj)
    return _row(obj)


def delete_entry(db: Session, owner_id: uuid.UUID, kind: EntryKind, entry_id: uuid.UUID) -> None:
    obj = _get_owned(db, owner_id, kind, entry_id)
    db.delete(obj)
    db.commit()


BULK_DELETE_KINDS = ("skills", "languages")


def delete_selected(db: Session, owner_id: uuid.UUID, kind: EntryKind, ids: list[uuid.UUID]) -> int:
    """Remove several entries of one kind at once (skills and languages). Only the owner's rows are touched;
    other ids are ignored. Saved resume versions keep their own copy."""
    removed = 0
    for obj in db.scalars(select(kind.model).where(kind.model.owner_id == owner_id, kind.model.id.in_(set(ids)))):
        db.delete(obj)
        removed += 1
    record_audit(db, "profile.items_deleted", actor_id=owner_id, entity_type=kind.key, meta={"count": removed})
    db.commit()
    return removed


def reorder(db: Session, owner_id: uuid.UUID, kind: EntryKind, ids: list[uuid.UUID]) -> list[dict]:
    entries = {e.id: e for e in list_entries(db, owner_id, kind)}
    if set(ids) != set(entries):
        raise AppError("Reorder must include every entry exactly once.", code="invalid_reorder")
    for i, eid in enumerate(ids):
        entries[eid].sort_order = i
    db.commit()
    return [_row(e) for e in list_entries(db, owner_id, kind)]


# ---------------------------------------------------------------- completeness
def completeness(data: dict) -> dict:
    """Transparent, weighted completeness indicator. Returns score and actionable hints."""
    p = data["profile"]
    exps = data["experiences"]
    checks = [
        ("contact", 15, bool(p["full_name"] and p["email"]), "Add your name and email."),
        ("headline", 10, bool(p["headline"]), "Add a professional headline."),
        ("summary", 15, len(p["summary"]) >= 80, "Write a professional summary (at least 80 characters)."),
        ("experience", 20, bool(exps) or len(data["projects"]) >= 2, "Add your work experience or projects."),
        (
            "achievements",
            10,
            sum(len(e["bullets"]) for e in exps) >= 3,
            "Add at least 3 achievement bullets across your roles.",
        ),
        ("education", 10, bool(data["education"]), "Add your education."),
        ("skills", 10, len(data["skills"]) >= 5, "Add at least 5 skills."),
        (
            "extras",
            5,
            bool(data["projects"] or data["certifications"]),
            "Add a project or certification.",
        ),
        ("links", 5, bool(p["linkedin"] or p["github"] or p["website"]), "Add a LinkedIn, GitHub or portfolio link."),
    ]
    score = sum(w for _, w, ok, _ in checks if ok)
    return {
        "score": score,
        "checks": [{"key": k, "weight": w, "done": ok, "hint": h} for k, w, ok, h in checks],
    }


def completeness_for(db: Session, owner_id: uuid.UUID) -> dict:
    return full_profile(db, owner_id)["completeness"]


# ---------------------------------------------------------------- import/export
def export_profile_json(db: Session, owner_id: uuid.UUID) -> dict:
    data = full_profile(db, owner_id)
    out: dict = {
        "format": "roleprint.profile.v1",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "profile": {k: v for k, v in data["profile"].items() if k != "updated_at"},
    }
    for key in KINDS:
        out[key] = [{k: v for k, v in e.items() if k not in {"id", "sort_order"}} for e in data[key]]
        if key == "skills":
            # Evidence IDs are instance-specific and cannot be re-linked on import.
            for e in out[key]:
                e["evidence_experience_ids"] = []
                e["evidence_project_ids"] = []
        if key == "experiences":
            for e in out[key]:
                e["bullets"] = [{k: v for k, v in b.items() if k != "id"} for b in e["bullets"]]
    return out


_DEDUPE_KEYS: dict[str, tuple[str, ...]] = {
    "experiences": ("title", "employer"),
    "education": ("institution", "qualification"),
    "projects": ("name",),
    "skills": ("name",),
    "certifications": ("name",),
    "languages": ("name",),
    "awards": ("title",),
    "publications": ("title",),
    "volunteering": ("role", "organization"),
}


def _dedupe_key(kind: str, values: dict) -> tuple[str, ...]:
    return tuple(re.sub(r"\s+", " ", str(values.get(k) or "")).strip().lower() for k in _DEDUPE_KEYS[kind])


def merge_profile_json(db: Session, owner_id: uuid.UUID, body: s.ProfileImportIn) -> dict:
    """Add reviewed entries to the existing Career DNA without deleting anything.

    Profile fields present in the payload overwrite current values (the user ticked them during
    review). Entries that duplicate an existing one (same identifying fields) are skipped.
    """
    p = get_or_create_profile(db, owner_id)
    added: dict[str, int] = {}
    skipped: dict[str, int] = {}
    try:
        for k, v in body.profile.model_dump(exclude_unset=True).items():
            if v not in (None, "", []):
                setattr(p, k, v)
        for key, kind in KINDS.items():
            existing = list_entries(db, owner_id, kind)
            seen = {_dedupe_key(key, _row(e)) for e in existing}
            next_order = max((e.sort_order for e in existing), default=-1) + 1
            added[key] = skipped[key] = 0
            for item in getattr(body, key):
                dk = _dedupe_key(key, item.model_dump())
                if dk in seen:
                    skipped[key] += 1
                    continue
                seen.add(dk)
                obj = kind.model(owner_id=owner_id, sort_order=next_order)
                next_order += 1
                _apply(db, owner_id, obj, item)
                db.add(obj)
                added[key] += 1
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {"added": added, "skipped": skipped}


def import_profile_json(db: Session, owner_id: uuid.UUID, body: s.ProfileImportIn) -> dict:
    """Replace the Career DNA with imported data, atomically."""
    p = get_or_create_profile(db, owner_id)
    try:
        for kind in KINDS.values():
            for e in list_entries(db, owner_id, kind):
                db.delete(e)
        db.flush()
        for k, v in body.profile.model_dump(exclude_unset=True).items():
            if v is not None:
                setattr(p, k, v)
        for key, kind in KINDS.items():
            for i, item in enumerate(getattr(body, key)):
                obj = kind.model(owner_id=owner_id, sort_order=i)
                _apply(db, owner_id, obj, item)
                db.add(obj)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return full_profile(db, owner_id)
