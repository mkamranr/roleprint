from __future__ import annotations

import io
import uuid
import zipfile

import pymupdf as fitz
from docx import Document as DocxDocument

from app.core.database import SessionLocal
from app.core.security import rate_limiter
from app.modules.documents import storage
from app.modules.imports.models import ResumeImport
from tests.conftest import seed_profile

RESUME_LINES = [
    "JORDAN RIVERA",
    "Product Designer",
    "jordan.rivera@example.com | +1 555 010 0199 | Toronto, Canada | linkedin.com/in/jordan-rivera-demo",
    "PROFESSIONAL SUMMARY",
    "Product designer with 7 years of experience shaping accessible B2B tools.",
    "EXPERIENCE",
    "Senior Product Designer | Northwind Traders | Toronto, Canada    Feb 2021 – Present",
    "• Led redesign of the billing workflow with engineering and support.",
    "• Built a shared component library adopted by 4 product teams.",
    "Contoso Ltd",
    "Product Designer, 06/2017 - 01/2021",
    "• Ran usability studies that informed onboarding changes.",
    "EDUCATION",
    "OCAD University",
    "BDes in Interaction Design, 2013 – 2017",
    "SKILLS",
    "Figma, Prototyping, User research, Accessibility",
    "LANGUAGES",
    "English (Native), French (Professional)",
]


def _docx(lines=RESUME_LINES) -> bytes:
    d = DocxDocument()
    for ln in lines:
        d.add_paragraph(ln)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def _pdf(lines=RESUME_LINES, encrypt=False) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    y = 50
    for ln in lines:
        page.insert_text((40, y), ln.replace("•", "-").replace("–", "-"), fontsize=9, fontname="helv")
        y += 14
    kw = {}
    if encrypt:
        kw = {"encryption": fitz.PDF_ENCRYPT_AES_256, "user_pw": "secret", "owner_pw": "secret"}
    return doc.tobytes(**kw)


def _scanned_pdf() -> bytes:
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 200, 200), 0)
    pix.clear_with(200)
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(page.rect, pixmap=pix)
    return doc.tobytes()


def _zipped(entries: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in entries.items():
            z.writestr(name, data)
    return buf.getvalue()


def _upload(c, data: bytes, name="resume.docx"):
    return c.post("/api/v1/imports", files={"file": (name, data, "application/octet-stream")})


def test_docx_import_parses_candidates(client):
    r = _upload(client, _docx())
    assert r.status_code == 201, r.text
    body = r.json()
    p = body["parsed"]
    assert body["kind"] == "docx" and body["status"] == "parsed"
    assert p["profile"]["email"]["value"] == "jordan.rivera@example.com"
    assert p["profile"]["full_name"]["value"] == "Jordan Rivera"
    exps = [(e["values"]["title"], e["values"]["employer"]) for e in p["experiences"]]
    assert exps == [("Senior Product Designer", "Northwind Traders"), ("Product Designer", "Contoso Ltd")]
    first = p["experiences"][0]["values"]
    assert first["start_date"] == "2021-02" and first["is_current"] is True
    assert len(first["bullets"]) == 2
    assert p["experiences"][1]["values"]["start_date"] == "2017-06"
    assert p["education"][0]["values"]["qualification"] == "BDes"
    assert {s["values"]["name"] for s in p["skills"]} >= {"Figma", "Accessibility"}
    assert p["languages"][1]["values"] == {"name": "French", "proficiency": "Professional"}
    for e in p["experiences"]:
        assert e["confidence"] in {"high", "medium", "low"} and e["source"]


def test_pdf_and_txt_imports(client):
    r = _upload(client, _pdf(), "cv.pdf")
    assert r.status_code == 201, r.text
    assert r.json()["kind"] == "pdf" and r.json()["page_count"] == 1
    assert r.json()["parsed"]["profile"]["email"]["value"] == "jordan.rivera@example.com"
    assert len(r.json()["parsed"]["experiences"]) == 2
    t = _upload(client, "\n".join(RESUME_LINES).encode("utf-8"), "cv.txt")
    assert t.status_code == 201, t.text
    assert t.json()["kind"] == "txt"
    assert len(t.json()["parsed"]["experiences"]) == 2


def test_rejection_cases(client):
    cases = {
        "scanned_pdf": _scanned_pdf(),
        "encrypted_pdf": _pdf(encrypt=True),
        "empty_file": b"",
        "unsupported_type": b"\x89PNG\r\n\x1a\n" + b"\x00" * 200,
        "invalid_file": b"%PDF-1.7 this is not really a pdf",
    }
    for code, data in cases.items():
        rate_limiter.reset()
        r = _upload(client, data, "x.pdf")
        assert r.status_code == 422, (code, r.text)
        assert r.json()["error"]["code"] == code, r.text


def test_unsafe_docx_containers_rejected(client):
    many = {"word/document.xml": b"<x/>", **{f"word/media/{i}.xml": b"x" for i in range(400)}}
    macro = {"word/document.xml": b"<x/>", "word/vbaProject.bin": b"bad"}
    bomb = {"word/document.xml": b"<x/>", "word/big.xml": b"0" * (40 * 1024 * 1024)}
    for data in (_zipped(many), _zipped(macro), _zipped(bomb)):
        rate_limiter.reset()
        r = _upload(client, data)
        assert r.status_code == 422, r.text
        assert r.json()["error"]["code"] == "unsafe_docx"
    rate_limiter.reset()
    r = _upload(client, _zipped({"hello.txt": b"just a zip"}))
    assert r.json()["error"]["code"] == "unsupported_type"


def test_oversized_upload_rejected(client):
    r = _upload(client, b"a" * (6 * 1024 * 1024), "big.txt")
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "too_large"


def test_import_rate_limit(client):
    data = _docx()
    codes = [_upload(client, data).status_code for _ in range(4)]
    assert codes == [201, 201, 201, 429]


def test_confirm_merge_appends_and_skips_duplicates(client):
    seed_profile(client)
    imp = _upload(client, _docx()).json()
    payload = {
        "mode": "merge",
        "data": {
            "profile": {"headline": "Product Designer"},
            "experiences": [
                {"title": "Senior Product Designer", "employer": "Northwind Traders", "start_date": "2021-02",
                 "is_current": True, "bullets": [{"text": "Led redesign of the billing workflow."}]},
                {"title": "Senior AI Engineer", "employer": "Alpha Data"},  # duplicate of the seeded role
            ],
            "skills": [{"name": "Figma"}, {"name": "python"}],  # "python" duplicates the seeded "Python"
        },
    }
    r = client.post(f"/api/v1/imports/{imp['id']}/confirm", json=payload)
    assert r.status_code == 200, r.text
    assert r.json()["added"]["experiences"] == 1 and r.json()["skipped"]["experiences"] == 1
    assert r.json()["skipped"]["skills"] == 1
    prof = client.get("/api/v1/profile").json()
    assert prof["profile"]["headline"] == "Product Designer"
    assert len(prof["experiences"]) == 2
    assert prof["experiences"][-1]["bullets"][0]["text"] == "Led redesign of the billing workflow."
    again = client.post(f"/api/v1/imports/{imp['id']}/confirm", json=payload)
    assert again.status_code == 409


def test_confirm_replace_and_validation(client):
    seed_profile(client)
    imp = _upload(client, _docx()).json()
    bad = client.post(f"/api/v1/imports/{imp['id']}/confirm",
                      json={"mode": "replace", "data": {"experiences": [{"title": "", "employer": "X"}]}})
    assert bad.status_code == 422
    ok = client.post(f"/api/v1/imports/{imp['id']}/confirm",
                     json={"mode": "replace", "data": {"skills": [{"name": "Figma"}]}})
    assert ok.status_code == 200, ok.text
    prof = client.get("/api/v1/profile").json()
    assert [s["name"] for s in prof["skills"]] == ["Figma"] and prof["experiences"] == []


def test_imports_are_private_and_deletable(client, other_client):
    imp = _upload(client, _docx()).json()
    with SessionLocal() as db:
        key = db.get(ResumeImport, uuid.UUID(imp["id"])).storage_key
    assert storage.path_for(key).exists()
    assert other_client.get(f"/api/v1/imports/{imp['id']}").status_code == 404
    assert other_client.post(f"/api/v1/imports/{imp['id']}/confirm", json={"data": {}}).status_code == 404
    assert other_client.delete(f"/api/v1/imports/{imp['id']}").status_code == 404
    assert other_client.get("/api/v1/imports").json() == []
    assert client.delete(f"/api/v1/imports/{imp['id']}").status_code == 204
    assert not storage.path_for(key).exists()
    assert client.get(f"/api/v1/imports/{imp['id']}").status_code == 404


def test_upload_requires_csrf(client):
    r = client.post("/api/v1/imports", files={"file": ("a.txt", b"x" * 100, "text/plain")},
                    headers={"X-CSRF-Token": "wrong"})
    assert r.status_code == 403
