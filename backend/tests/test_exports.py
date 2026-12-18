from __future__ import annotations

import io

import pytest
from docx import Document as DocxDocument

from app.modules.templates.catalog import TEMPLATES
from app.modules.documents.validate import extract_pdf_text
from tests.conftest import seed_profile


def _resume(c, template="meridian"):
    seed_profile(c)
    return c.post("/api/v1/resumes", json={"title": "Export test", "template_slug": template}).json()


@pytest.mark.parametrize("template", [t["slug"] for t in TEMPLATES])
@pytest.mark.parametrize("fmt", ["pdf", "docx"])
def test_every_template_exports_valid_files(client, template, fmt):
    r = _resume(client, template)
    e = client.post(f"/api/v1/resumes/{r['id']}/export", json={"format": fmt})
    assert e.status_code == 201, e.text
    body = e.json()
    failed = [c for c in body["validation"]["checks"] if c["status"] == "fail"]
    assert body["validation"]["passed"], failed
    dl = client.get(body["download_url"])
    assert dl.status_code == 200
    assert dl.headers["cache-control"].startswith("private")
    if fmt == "pdf":
        assert dl.content[:4] == b"%PDF"
        text, pages = extract_pdf_text(dl.content)
        assert "Alex Johnson" in text and "Lead AI projects" in text
        assert pages >= 1
    else:
        doc = DocxDocument(io.BytesIO(dl.content))
        texts = [p.text for p in doc.paragraphs]
        assert texts[0] == "Alex Johnson"
        assert any(p.style.name == "Heading 1" for p in doc.paragraphs)  # semantic headings


def test_export_uses_snapshot_and_reuses_unchanged_version(client):
    r = _resume(client)
    e1 = client.post(f"/api/v1/resumes/{r['id']}/export", json={"format": "pdf"}).json()
    e2 = client.post(f"/api/v1/resumes/{r['id']}/export", json={"format": "docx"}).json()
    assert e1["version_id"] == e2["version_id"]  # no change -> same snapshot
    content = r["content"]
    content["sections"][0]["text"] = "Updated summary for export."
    client.patch(f"/api/v1/resumes/{r['id']}", json={"lock_version": r["lock_version"], "content": content})
    e3 = client.post(f"/api/v1/resumes/{r['id']}/export", json={"format": "pdf"}).json()
    assert e3["version_id"] != e1["version_id"]
    assert "Updated summary for export." in e3["validation"]["text_preview"]


def test_hidden_sections_are_not_exported(client):
    r = _resume(client)
    content = r["content"]
    for s in content["sections"]:
        if s["type"] == "projects":
            s["visible"] = False
    client.patch(f"/api/v1/resumes/{r['id']}", json={"lock_version": r["lock_version"], "content": content})
    e = client.post(f"/api/v1/resumes/{r['id']}/export", json={"format": "pdf"}).json()
    assert "SecureFix" not in e["validation"]["text_preview"]


def test_unicode_content_exports(client):
    r = _resume(client)
    content = r["content"]
    content["header"]["full_name"] = "Zoë Müller-Łukasz"
    client.patch(f"/api/v1/resumes/{r['id']}", json={"lock_version": r["lock_version"], "content": content})
    for fmt in ("pdf", "docx"):
        e = client.post(f"/api/v1/resumes/{r['id']}/export", json={"format": fmt}).json()
        assert e["validation"]["passed"], e["validation"]["checks"]


def test_download_isolation(client, other_client):
    r = _resume(client)
    e = client.post(f"/api/v1/resumes/{r['id']}/export", json={"format": "pdf"}).json()
    assert other_client.get(e["download_url"]).status_code == 404
    assert other_client.get(f"/api/v1/resumes/{r['id']}/exports").status_code == 404
    assert other_client.get(f"/api/v1/resumes/{r['id']}/plain-text").status_code == 404


def test_plain_text_preview(client):
    r = _resume(client)
    t = client.get(f"/api/v1/resumes/{r['id']}/plain-text").text
    assert t.startswith("Alex Johnson")
    assert t.index("PROFESSIONAL SUMMARY") < t.index("EXPERIENCE")
