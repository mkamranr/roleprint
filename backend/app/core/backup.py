"""Portable backup and restore of the whole installation (database rows + private files).

The archive is database-engine independent: every table is written as JSON lines, so a backup taken from
SQLite can be restored into PostgreSQL and vice versa. A manifest records the schema revision, row counts
and a SHA-256 checksum for every member; restore verifies all of them before touching the database.

Engine-native dumps (``pg_dump``) remain a good complement for large PostgreSQL installations; see
docs/operations.md.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import tarfile
import uuid
from datetime import date, datetime, timezone
from pathlib import Path, PurePosixPath

from sqlalchemy import Date, DateTime, LargeBinary, delete, func, insert, inspect, select, text
from sqlalchemy.types import Uuid

import app.models  # noqa: F401  (register all tables)
from app.core.config import get_settings
from app.core.database import Base, engine
from app.modules.documents import storage

FORMAT = "roleprint.backup.v1"
_BACKED_UP_AREAS = tuple(a for a in storage.AREAS if a != "tmp")


class BackupError(Exception):
    pass


def _revision(conn) -> str:
    if not inspect(conn).has_table("alembic_version"):  # schema created without Alembic (tests)
        return ""
    return conn.execute(text("SELECT version_num FROM alembic_version")).scalar() or ""


def _encode(v):
    if isinstance(v, uuid.UUID):
        return str(v)
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if isinstance(v, (bytes, bytearray)):
        return {"__b64__": base64.b64encode(v).decode()}
    return v


def _decode(col, v):
    if v is None:
        return None
    t = col.type
    if isinstance(t, Uuid):
        return uuid.UUID(v)
    if isinstance(t, DateTime):
        d = datetime.fromisoformat(v)
        return d.replace(tzinfo=timezone.utc) if t.timezone and d.tzinfo is None else d
    if isinstance(t, Date):
        return date.fromisoformat(v)
    if isinstance(t, LargeBinary) and isinstance(v, dict):
        return base64.b64decode(v["__b64__"])
    return v  # JSON, strings, numbers, booleans


def _add(tar: tarfile.TarFile, name: str, data: bytes, sums: dict[str, str] | None) -> None:
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mtime = int(datetime.now(timezone.utc).timestamp())
    info.mode = 0o600
    tar.addfile(info, io.BytesIO(data))
    if sums is not None:
        sums[name] = hashlib.sha256(data).hexdigest()


def create_backup(out_path: Path) -> dict:
    sums: dict[str, str] = {}
    counts: dict[str, int] = {}
    files = 0
    with engine.connect() as conn, tarfile.open(out_path, "w:gz") as tar:
        revision = _revision(conn)
        for table in Base.metadata.sorted_tables:
            lines = [json.dumps({k: _encode(v) for k, v in row.items()}, ensure_ascii=False)
                     for row in conn.execute(select(table)).mappings()]
            counts[table.name] = len(lines)
            _add(tar, f"db/{table.name}.jsonl", "\n".join(lines).encode(), sums)
        root = storage.root()
        for area in _BACKED_UP_AREAS:
            for p in sorted((root / area).rglob("*")) if (root / area).exists() else []:
                if p.is_file():
                    _add(tar, f"files/{p.relative_to(root).as_posix()}", p.read_bytes(), sums)
                    files += 1
        manifest = {"format": FORMAT, "created_at": datetime.now(timezone.utc).isoformat(),
                    "app_version": get_settings().app_version, "schema_revision": revision,
                    "tables": counts, "files": files, "sha256": sums}
        _add(tar, "manifest.json", json.dumps(manifest, indent=1).encode(), None)
    return manifest


def _read_verified(archive: Path) -> tuple[dict, dict[str, bytes]]:
    members: dict[str, bytes] = {}
    with tarfile.open(archive, "r:gz") as tar:
        for m in tar.getmembers():
            pure = PurePosixPath(m.name)
            if not m.isfile() or pure.is_absolute() or ".." in pure.parts:
                raise BackupError(f"Unsafe or unexpected archive member: {m.name}")
            members[m.name] = tar.extractfile(m).read()  # type: ignore[union-attr]
    if "manifest.json" not in members:
        raise BackupError("manifest.json is missing; this is not a Roleprint backup.")
    manifest = json.loads(members.pop("manifest.json"))
    if manifest.get("format") != FORMAT:
        raise BackupError(f"Unsupported backup format: {manifest.get('format')!r}")
    if set(members) != set(manifest["sha256"]):
        raise BackupError("The archive contents don't match its manifest.")
    for name, data in members.items():
        if hashlib.sha256(data).hexdigest() != manifest["sha256"][name]:
            raise BackupError(f"Checksum mismatch for {name}; the backup is corrupted.")
    return manifest, members


def verify_backup(archive: Path) -> dict:
    manifest, _ = _read_verified(archive)
    return manifest


def restore_backup(archive: Path, *, force: bool = False) -> dict:
    """Restore into an empty database migrated to the backup's schema revision.

    ``force`` replaces all existing rows and private files. Everything is verified before any change, and
    the database part runs in one transaction.
    """
    manifest, members = _read_verified(archive)
    with engine.begin() as conn:
        current = _revision(conn)
        if manifest["schema_revision"] and current != manifest["schema_revision"]:
            raise BackupError(f"Schema mismatch: the backup is at revision {manifest['schema_revision']!r} but the "
                              f"database is at {current!r}. Run `alembic upgrade {manifest['schema_revision']}` "
                              "on an empty database, restore, then upgrade.")
        users = Base.metadata.tables["users"]
        if conn.execute(select(func.count()).select_from(users)).scalar() and not force:
            raise BackupError("The database already contains data. Restore into an empty database, or pass "
                              "--force to replace everything.")
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(delete(table))
        for table in Base.metadata.sorted_tables:
            raw = members.get(f"db/{table.name}.jsonl", b"").decode()
            rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
            batch = [{k: _decode(table.columns[k], v) for k, v in r.items() if k in table.columns} for r in rows]
            for i in range(0, len(batch), 500):
                conn.execute(insert(table), batch[i:i + 500])
    root = storage.root().resolve()
    if force:
        for area in _BACKED_UP_AREAS:
            for p in (root / area).rglob("*") if (root / area).exists() else []:
                if p.is_file():
                    p.unlink()
    for name, data in members.items():
        if not name.startswith("files/"):
            continue
        dest = (root / name[len("files/"):]).resolve()
        if root not in dest.parents:
            raise BackupError(f"Unsafe file path: {name}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return manifest
