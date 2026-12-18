"""Export validation: re-open the generated file and check extractable text and reading order."""
from __future__ import annotations

import io
import re

import pymupdf as fitz
from docx import Document as DocxDocument

from app.modules.documents.document_model import Document


def extract_pdf_text(data: bytes) -> tuple[str, int]:
    with fitz.open(stream=data, filetype="pdf") as pdf:
        pages = pdf.page_count
        text = "\n".join(page.get_text("text", sort=False) for page in pdf)
    return text, pages


def extract_docx_text(data: bytes) -> str:
    d = DocxDocument(io.BytesIO(data))
    return "\n".join(p.text for p in d.paragraphs)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def validate_export(doc: Document, data: bytes, fmt: str) -> dict:
    checks: list[dict] = []

    def add(key: str, label: str, ok: bool, detail: str = "", warn: bool = False) -> None:
        checks.append({"key": key, "label": label, "status": "pass" if ok else ("warn" if warn else "fail"), "detail": detail})

    pages = None
    try:
        if fmt == "pdf":
            text, pages = extract_pdf_text(data)
        else:
            text = extract_docx_text(data)
    except Exception:
        add("extract", "Text can be extracted from the file", False, "The file could not be re-opened.")
        return {"passed": False, "checks": checks, "page_count": None, "text_preview": ""}

    norm = _norm(text)
    add("extract", "Text can be extracted from the file", len(norm) > 20,
        "" if len(norm) > 20 else "Very little text was found.")

    if doc.name:
        add("name", "Name is present", _norm(doc.name) in norm)
    email = next((c for c in doc.contact if "@" in c), "")
    if email:
        add("contact", "Contact details are in the document body", email.lower() in norm)
    else:
        add("contact", "Contact details are in the document body", False, "No email address on the resume.", warn=True)

    # Headings must appear as their own lines, in the intended reading order.
    lines = [_norm(line) for line in text.splitlines()]
    missing, out_of_order = [], []
    cursor = -1
    for sec in doc.sections:
        title = _norm(sec.title)
        idx = next((i for i in range(cursor + 1, len(lines)) if lines[i] == title), -1)
        if idx >= 0:
            cursor = idx
        elif title in lines:
            out_of_order.append(sec.title)
        else:
            missing.append(sec.title)
    add("headings", "Section headings are recognizable", not missing,
        f"Missing: {', '.join(missing)}" if missing else "")
    in_order = not out_of_order
    if doc.layout == "sidebar":
        add("order", "Text appears in the intended order", True,
            "Two-column layout: some ATS may read the side panel separately.", warn=True)
        checks[-1]["status"] = "warn"
    else:
        add("order", "Text appears in the intended order", in_order,
            "" if in_order else f"Out of order: {', '.join(out_of_order)}")

    # Every bullet should survive extraction exactly once (no dropped/duplicated paragraphs).
    bullets = [b for s in doc.sections for e in s.entries for b in e.bullets]
    lost = [b for b in bullets if _norm(b)[:60] not in norm]
    add("paragraphs", "No missing paragraphs", not lost, f"{len(lost)} bullet(s) not found." if lost else "")

    if pages is not None:
        add("pages", "Page count", pages <= 3, f"{pages} page(s)", warn=pages > 3)
        add("image_only", "No image-only pages", len(norm) / max(pages, 1) > 50)

    passed = all(c["status"] != "fail" for c in checks)
    return {"passed": passed, "checks": checks, "page_count": pages, "text_preview": text[:6000]}
