"""Resume Studio service: working copies, autosave with optimistic locking, immutable versions."""
from __future__ import annotations

import copy
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import AppError, Conflict, NotFound
from app.modules.audit.models import record_audit
from app.modules.profiles.service import full_profile
from app.modules.resumes.models import Resume, ResumeVersion
from app.modules.resumes.schemas import DEFAULT_TITLES, ResumeContent, ResumeCreate, ResumePatch
from app.modules.templates.catalog import BY_SLUG, get_template

BASE_ORDER = [
    "summary", "experience", "skills", "education", "projects", "certifications",
    "languages", "awards", "publications", "volunteering",
]
ALWAYS_INCLUDE = {"summary", "experience", "skills", "education"}


# ---------------------------------------------------------------- content building
def _items_from_profile(kind: str, entries: list[dict]) -> list[dict]:
    items = []
    for e in entries:
        it: dict = {"source_id": e["id"]}
        if kind == "experience":
            it |= {
                "title": e["title"], "subtitle": e["employer"], "location": e["location"],
                "start_date": e["start_date"], "end_date": e["end_date"], "is_current": e["is_current"],
                "text": e["description"], "bullets": [b["text"] for b in e["bullets"]],
                "technologies": e["technologies"],
            }
        elif kind == "education":
            title = e["qualification"]
            if e["field_of_study"]:
                title = f"{title}, {e['field_of_study']}" if title else e["field_of_study"]
            it |= {
                "title": title, "subtitle": e["institution"], "location": e["location"],
                "start_date": e["start_date"], "end_date": e["end_date"], "text": e["details"],
            }
        elif kind == "projects":
            it |= {
                "title": e["name"], "subtitle": e["role"], "text": e["description"],
                "technologies": e["technologies"], "url": e["url"],
                "start_date": e["start_date"], "end_date": e["end_date"],
            }
        elif kind == "skills":
            it |= {"title": e["name"], "subtitle": e["category"]}
        elif kind == "certifications":
            it |= {"title": e["name"], "subtitle": e["issuer"], "end_date": e["issue_date"], "url": e["credential_url"]}
        elif kind == "languages":
            it |= {"title": e["name"], "subtitle": e["proficiency"]}
        elif kind == "awards":
            it |= {"title": e["title"], "subtitle": e["issuer"], "end_date": e["date"], "text": e["description"]}
        elif kind == "publications":
            it |= {"title": e["title"], "subtitle": e["publisher"], "end_date": e["date"], "url": e["url"]}
        elif kind == "volunteering":
            it |= {
                "title": e["role"], "subtitle": e["organization"], "start_date": e["start_date"],
                "end_date": e["end_date"], "text": e["description"],
            }
        items.append(it)
    return items


def build_content_from_profile(profile: dict, template_slug: str) -> dict:
    p = profile["profile"]
    links = [{"label": label, "url": p[key]} for label, key in
             (("LinkedIn", "linkedin"), ("GitHub", "github"), ("Portfolio", "website")) if p.get(key)]
    seen_urls = {link["url"].rstrip("/").lower() for link in links}
    for link in p.get("links") or []:
        if link["url"].rstrip("/").lower() not in seen_urls:
            links.append(link)
            seen_urls.add(link["url"].rstrip("/").lower())
    header = {
        "full_name": p["full_name"], "headline": p["headline"], "email": p["email"],
        "phone": p["phone"], "location": p["location"], "links": links[:10],
    }
    priority = get_template(template_slug)["style"].get("section_priority", [])
    order = list(dict.fromkeys([*priority, *BASE_ORDER]))
    source_key = {"experience": "experiences"}
    sections = []
    for kind in order:
        if kind == "summary":
            sections.append({"id": "summary", "type": "summary", "title": DEFAULT_TITLES["summary"], "text": p["summary"]})
            continue
        entries = profile.get(source_key.get(kind, kind), [])
        if not entries and kind not in ALWAYS_INCLUDE:
            continue
        sections.append({
            "id": kind, "type": kind, "title": DEFAULT_TITLES[kind],
            "items": _items_from_profile(kind, entries),
        })
    # Validate/normalize through the schema so stored content always matches the contract.
    return ResumeContent.model_validate({"header": header, "sections": sections}).model_dump()


# ---------------------------------------------------------------- serialization
def summary_out(r: Resume) -> dict:
    return {
        "id": r.id, "title": r.title, "target_role": r.target_role, "target_country": r.target_country,
        "template_slug": r.template_slug, "status": r.status, "source_type": r.source_type,
        "latest_version_no": r.latest_version_no, "lock_version": r.lock_version,
        "created_at": r.created_at, "updated_at": r.updated_at,
    }


def resume_out(r: Resume) -> dict:
    return summary_out(r) | {"content": r.content, "style": r.style or {}, "job_analysis_id": r.job_analysis_id}


def version_out(v: ResumeVersion, detail: bool = False) -> dict:
    out = {
        "id": v.id, "version_no": v.version_no, "source_type": v.source_type,
        "change_summary": v.change_summary, "template_slug": v.template_slug, "title": v.title,
        "created_at": v.created_at,
    }
    if detail:
        out |= {"content": v.content, "style": v.style or {}}
    return out


# ---------------------------------------------------------------- queries
def get_owned(db: Session, owner_id: uuid.UUID, resume_id: uuid.UUID) -> Resume:
    r = db.get(Resume, resume_id)
    if r is None or r.owner_id != owner_id:
        raise NotFound("Resume not found.")
    return r


def list_resumes(db: Session, owner_id: uuid.UUID, status: str | None = None) -> list[Resume]:
    q = select(Resume).where(Resume.owner_id == owner_id)
    if status:
        q = q.where(Resume.status == status)
    return list(db.scalars(q.order_by(Resume.updated_at.desc())))


def _validate_template(slug: str) -> dict:
    if slug not in BY_SLUG:
        raise AppError("Unknown template.", code="invalid_template")
    return BY_SLUG[slug]


def _snapshot(db: Session, r: Resume, source_type: str, summary: str, source_ref: str = "") -> ResumeVersion:
    next_no = (db.scalar(select(func.max(ResumeVersion.version_no)).where(ResumeVersion.resume_id == r.id)) or 0) + 1
    v = ResumeVersion(
        resume_id=r.id, owner_id=r.owner_id, version_no=next_no, source_type=source_type,
        source_ref=source_ref, change_summary=summary, template_slug=r.template_slug,
        template_version=r.template_version, title=r.title, target_role=r.target_role,
        target_country=r.target_country, content=copy.deepcopy(r.content), style=copy.deepcopy(r.style or {}),
    )
    r.latest_version_no = next_no
    db.add(v)
    return v


# ---------------------------------------------------------------- commands
def create_from_profile(db: Session, owner_id: uuid.UUID, body: ResumeCreate, profile: dict | None = None) -> Resume:
    """``profile`` lets Job Match pass Career DNA with answers meant for this resume only (never saved)."""
    tpl = _validate_template(body.template_slug)
    content = build_content_from_profile(profile or full_profile(db, owner_id), body.template_slug)
    r = Resume(
        owner_id=owner_id, title=body.title, target_role=body.target_role,
        target_country=body.target_country.upper(), template_slug=tpl["slug"], template_version=tpl["version"],
        source_type="profile", content=content, style={},
    )
    db.add(r)
    db.flush()
    _snapshot(db, r, "profile", "Created from Career DNA")
    record_audit(db, "resume.created", actor_id=owner_id, entity_type="resume", entity_id=r.id)
    db.commit()
    return r


def update(db: Session, owner_id: uuid.UUID, resume_id: uuid.UUID, body: ResumePatch) -> Resume:
    r = get_owned(db, owner_id, resume_id)
    if body.lock_version != r.lock_version:
        raise Conflict(
            "This resume was changed in another tab or device. Reload to see the latest version.",
            code="edit_conflict",
        )
    data = body.model_dump(exclude_unset=True, exclude={"lock_version"})
    if "template_slug" in data and data["template_slug"] is not None:
        tpl = _validate_template(data["template_slug"])
        r.template_version = tpl["version"]
    if data.get("target_country") is not None:
        data["target_country"] = data["target_country"].upper()
    if "style" in data and data["style"] is not None:
        data["style"] = {k: v for k, v in data["style"].items() if v is not None}
    for k, v in data.items():
        if v is not None:
            setattr(r, k, v)
    r.lock_version += 1
    db.commit()
    return r


def create_version(db: Session, owner_id: uuid.UUID, resume_id: uuid.UUID, summary: str) -> ResumeVersion:
    r = get_owned(db, owner_id, resume_id)
    v = _snapshot(db, r, "manual", summary or "Saved version")
    db.commit()
    return v


def ensure_snapshot_for_export(db: Session, r: Resume) -> ResumeVersion:
    """Exports always render from an immutable snapshot; create one if the working copy changed."""
    latest = db.scalar(
        select(ResumeVersion)
        .where(ResumeVersion.resume_id == r.id)
        .order_by(ResumeVersion.version_no.desc())
        .limit(1)
    )
    if (
        latest is not None
        and latest.content == r.content
        and (latest.style or {}) == (r.style or {})
        and latest.template_slug == r.template_slug
    ):
        return latest
    v = _snapshot(db, r, "export", "Snapshot created for export")
    db.commit()
    return v


def list_versions(db: Session, owner_id: uuid.UUID, resume_id: uuid.UUID) -> list[ResumeVersion]:
    get_owned(db, owner_id, resume_id)
    return list(
        db.scalars(
            select(ResumeVersion)
            .where(ResumeVersion.resume_id == resume_id, ResumeVersion.owner_id == owner_id)
            .order_by(ResumeVersion.version_no.desc())
        )
    )


def get_version(db: Session, owner_id: uuid.UUID, resume_id: uuid.UUID, version_id: uuid.UUID) -> ResumeVersion:
    v = db.get(ResumeVersion, version_id)
    if v is None or v.owner_id != owner_id or v.resume_id != resume_id:
        raise NotFound("Version not found.")
    return v


def restore_version(db: Session, owner_id: uuid.UUID, resume_id: uuid.UUID, version_id: uuid.UUID) -> Resume:
    """Reverting creates a new version; history is never destroyed."""
    r = get_owned(db, owner_id, resume_id)
    v = get_version(db, owner_id, resume_id, version_id)
    r.content = copy.deepcopy(v.content)
    r.style = copy.deepcopy(v.style or {})
    r.template_slug = v.template_slug
    r.template_version = v.template_version
    r.lock_version += 1
    _snapshot(db, r, "restored", f"Restored from version {v.version_no}", source_ref=str(v.id))
    db.commit()
    return r


def duplicate(db: Session, owner_id: uuid.UUID, resume_id: uuid.UUID, title: str | None) -> Resume:
    src = get_owned(db, owner_id, resume_id)
    r = Resume(
        owner_id=owner_id, title=title or f"{src.title} (copy)", target_role=src.target_role,
        target_country=src.target_country, template_slug=src.template_slug,
        template_version=src.template_version, source_type="duplicated",
        content=copy.deepcopy(src.content), style=copy.deepcopy(src.style or {}),
        job_analysis_id=src.job_analysis_id, job_answers=copy.deepcopy(src.job_answers or []),
    )
    db.add(r)
    db.flush()
    _snapshot(db, r, "duplicated", f"Duplicated from “{src.title}”", source_ref=str(src.id))
    db.commit()
    return r


def refresh_from_profile(db: Session, owner_id: uuid.UUID, resume_id: uuid.UUID, lock_version: int) -> Resume:
    """Journey E: explicitly pull the latest Career DNA into a resume (keeps section titles/visibility/order)."""
    r = get_owned(db, owner_id, resume_id)
    if lock_version != r.lock_version:
        raise Conflict("This resume was changed elsewhere. Reload and try again.", code="edit_conflict")
    # Answers given in Job Match for this resume only are re-applied, so a refresh doesn't drop them.
    from app.modules.jobmatch.answers import overlay

    fresh = build_content_from_profile(overlay(full_profile(db, owner_id), r.job_answers or []), r.template_slug)
    fresh_by_type = {s["type"]: s for s in fresh["sections"]}
    merged = []
    for sec in r.content.get("sections", []):
        if sec["type"] in fresh_by_type and sec["type"] != "custom":
            new = fresh_by_type.pop(sec["type"])
            merged.append(new | {"id": sec["id"], "title": sec["title"], "visible": sec.get("visible", True)})
        else:
            merged.append(sec)
    merged.extend(fresh_by_type.values())
    r.content = ResumeContent.model_validate({"header": fresh["header"], "sections": merged}).model_dump()
    r.lock_version += 1
    _snapshot(db, r, "profile", "Updated from Career DNA")
    db.commit()
    return r


def delete(db: Session, owner_id: uuid.UUID, resume_id: uuid.UUID) -> None:
    r = get_owned(db, owner_id, resume_id)
    record_audit(db, "resume.deleted", actor_id=owner_id, entity_type="resume", entity_id=r.id)
    db.delete(r)
    db.commit()


# ---------------------------------------------------------------- compare
def _flatten(content: dict) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for s in content.get("sections", []):
        lines: list[str] = []
        if s.get("text"):
            lines.append(s["text"])
        for it in s.get("items", []):
            head = " — ".join(x for x in (it.get("title"), it.get("subtitle")) if x)
            if head:
                lines.append(head)
            lines.extend(it.get("bullets", []))
            if it.get("text"):
                lines.append(it["text"])
        out[s.get("title") or s["type"]] = lines
    return out


def compare_versions(db: Session, owner_id: uuid.UUID, resume_id: uuid.UUID, a_id: uuid.UUID, b_id: uuid.UUID) -> dict:
    a = get_version(db, owner_id, resume_id, a_id)
    b = get_version(db, owner_id, resume_id, b_id)
    fa, fb = _flatten(a.content), _flatten(b.content)
    order_a = [s.get("title") or s["type"] for s in a.content.get("sections", [])]
    order_b = [s.get("title") or s["type"] for s in b.content.get("sections", [])]
    sections = []
    for name in dict.fromkeys([*order_a, *order_b]):
        la, lb = fa.get(name), fb.get(name)
        if la is None:
            sections.append({"section": name, "status": "added", "added": lb, "removed": []})
        elif lb is None:
            sections.append({"section": name, "status": "removed", "added": [], "removed": la})
        else:
            added = [x for x in lb if x not in la]
            removed = [x for x in la if x not in lb]
            sections.append({
                "section": name, "status": "changed" if added or removed else "unchanged",
                "added": added, "removed": removed,
            })
    return {
        "a": version_out(a), "b": version_out(b),
        "reordered": [x for x in order_a if x in order_b] != [x for x in order_b if x in order_a],
        "template_changed": a.template_slug != b.template_slug,
        "sections": sections,
    }


def export_resumes_json(db: Session, owner_id: uuid.UUID) -> list[dict]:
    out = []
    for r in list_resumes(db, owner_id):
        d = resume_out(r)
        d["id"] = str(d["id"])
        d["created_at"] = d["created_at"].isoformat()
        d["updated_at"] = d["updated_at"].isoformat()
        d["versions"] = [
            {**version_out(v, detail=True), "id": str(v.id), "created_at": v.created_at.isoformat()}
            for v in list_versions(db, owner_id, r.id)
        ]
        out.append(d)
    return out
