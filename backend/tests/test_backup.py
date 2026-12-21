"""Backup → wipe → restore round trip, and refusal of unsafe or corrupted archives."""
from __future__ import annotations

import io
import json
import shutil
import tarfile

import pytest

from app.core.backup import BackupError, create_backup, restore_backup, verify_backup
from app.core.database import Base, engine
from app.modules.documents import storage
from tests.conftest import PASSWORD, ApiClient, app, seed_profile


def _world(c):
    seed_profile(c)
    r = c.post("/api/v1/resumes", json={"title": "Backed up"}).json()
    ex = c.post(f"/api/v1/resumes/{r['id']}/export", json={"format": "pdf"}).json()
    return r, ex


def _wipe():
    with engine.begin() as conn:
        for t in reversed(Base.metadata.sorted_tables):
            conn.execute(t.delete())
    for area in ("uploads", "exports"):
        shutil.rmtree(storage.root() / area, ignore_errors=True)
    storage.ensure_dirs()


def test_backup_restore_round_trip(client, tmp_path):
    resume, export = _world(client)
    pdf_before = client.get(f"/api/v1/exports/{export['id']}/download").content
    archive = tmp_path / "rp.tar.gz"
    m = create_backup(archive)
    assert m["tables"]["users"] == 1 and m["files"] >= 1 and verify_backup(archive)["sha256"] == m["sha256"]

    _wipe()
    restore_backup(archive)

    c = ApiClient(app)
    assert c.post("/api/v1/auth/login", json={"email": "alex@example.com", "password": PASSWORD}).status_code == 200
    got = c.get(f"/api/v1/resumes/{resume['id']}").json()
    assert got["title"] == "Backed up" and got["content"] == resume["content"]
    assert c.get("/api/v1/profile").json()["experiences"][0]["employer"] == "Alpha Data"
    assert c.get(f"/api/v1/exports/{export['id']}/download").content == pdf_before


def test_restore_refuses_non_empty_database_unless_forced(client, tmp_path):
    _world(client)
    archive = tmp_path / "rp.tar.gz"
    create_backup(archive)
    client.post("/api/v1/resumes", json={"title": "Created after the backup"})
    with pytest.raises(BackupError, match="already contains data"):
        restore_backup(archive)
    restore_backup(archive, force=True)
    with engine.connect() as conn:
        rows = conn.execute(Base.metadata.tables["resumes"].select()).fetchall()
    assert [r.title for r in rows] == ["Backed up"]


def _rewrite(src, dst, mutate):
    with tarfile.open(src, "r:gz") as tin, tarfile.open(dst, "w:gz") as tout:
        for m in tin.getmembers():
            data = tin.extractfile(m).read()
            name, data = mutate(m.name, data)
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tout.addfile(info, io.BytesIO(data))


def test_corrupted_or_malicious_archives_are_rejected(client, tmp_path):
    _world(client)
    good = tmp_path / "good.tar.gz"
    create_backup(good)

    tampered = tmp_path / "tampered.tar.gz"
    _rewrite(good, tampered, lambda n, d: (n, d.replace(b"Alpha Data", b"Evil Corp") if n == "db/experiences.jsonl" else d))
    with pytest.raises(BackupError, match="Checksum mismatch"):
        verify_backup(tampered)

    traversal = tmp_path / "traversal.tar.gz"
    _rewrite(good, traversal, lambda n, d: ("../../evil.txt" if n.startswith("files/") else n, d))
    with pytest.raises(BackupError, match="Unsafe"):
        verify_backup(traversal)

    wrong = tmp_path / "wrong.tar.gz"
    _rewrite(good, wrong, lambda n, d: (n, json.dumps({**json.loads(d), "format": "other"}).encode()
                                        if n == "manifest.json" else d))
    with pytest.raises(BackupError, match="Unsupported backup format"):
        verify_backup(wrong)
