"""Private file storage on a mounted volume, keyed by opaque identifiers (never user filenames)."""
from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from app.core.config import get_settings

AREAS = ("uploads", "exports", "tmp")


def root() -> Path:
    return Path(get_settings().storage_root).resolve()


def ensure_dirs() -> None:
    for area in AREAS:
        (root() / area).mkdir(parents=True, exist_ok=True)


def _safe_path(key: str) -> Path:
    base = root()
    p = (base / key).resolve()
    if base not in p.parents:
        raise ValueError("Invalid storage key")
    return p


def put(area: str, owner_id: uuid.UUID, ext: str, data: bytes) -> str:
    assert area in AREAS and ext.isalnum()
    key = f"{area}/{owner_id.hex}/{uuid.uuid4().hex}.{ext}"
    p = _safe_path(key)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".part")
    tmp.write_bytes(data)
    tmp.replace(p)
    return key


def read(key: str) -> bytes:
    return _safe_path(key).read_bytes()


def path_for(key: str) -> Path:
    return _safe_path(key)


def delete(key: str) -> None:
    try:
        _safe_path(key).unlink(missing_ok=True)
    except ValueError:
        pass


def delete_owner(owner_id: uuid.UUID) -> None:
    for area in AREAS:
        d = root() / area / owner_id.hex
        if d.is_dir():
            shutil.rmtree(d, ignore_errors=True)


def is_writable() -> bool:
    try:
        ensure_dirs()
        probe = root() / "tmp" / f".probe-{uuid.uuid4().hex}"
        probe.write_bytes(b"ok")
        probe.unlink()
        return True
    except OSError:
        return False
