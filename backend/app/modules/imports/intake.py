"""Upload intake for legacy resumes (spec §11.1–11.2).

The file format is decided from content signatures, never from the browser-supplied MIME type
or the filename. Nothing is extracted to disk and no embedded content is executed.
"""
from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass

import pymupdf as fitz
from docx import Document as DocxDocument

from app.core.config import get_settings
from app.core.exceptions import AppError

MAX_ZIP_ENTRIES = 300
MAX_ZIP_EXPANDED = 30 * 1024 * 1024
MAX_ZIP_RATIO = 200  # per-entry compression ratio above which we assume a zip bomb
MIN_CHARS_PER_PAGE = 50
MAX_TEXT_CHARS = 60_000

MESSAGES = {
    "too_large": "The file is larger than the {mb} MB limit.",
    "empty_file": "The file is empty.",
    "unsupported_type": "Only DOCX, text-based PDF and TXT files are supported. Legacy .doc files can be re-saved as DOCX.",
    "encrypted_pdf": "This PDF is password-protected. Remove the password and upload it again.",
    "invalid_file": "The file could not be read. It may be damaged or not a real {kind} file.",
    "unsafe_docx": "This DOCX file has a structure we don't accept (macros, nested archives or unusually large content).",
    "scanned_pdf": (
        "This PDF appears to be scanned images without selectable text. Roleprint can't read it yet. "
        "Export the original document as DOCX or as a text-based PDF and try again."
    ),
    "no_text": "No readable text was found in the file.",
}


class ImportRejected(AppError):
    status_code = 422

    def __init__(self, code: str, **fmt: object):
        super().__init__(MESSAGES[code].format(**fmt), code=code)


@dataclass
class Intake:
    kind: str  # pdf | docx | txt
    text: str
    page_count: int


def _sniff(data: bytes) -> str:
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"PK\x03\x04"):
        return "zip"
    return "text"


def _decode_text(data: bytes) -> str:
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return data.decode("utf-16")
        except UnicodeDecodeError as e:
            raise ImportRejected("unsupported_type") from e
    if b"\x00" in data[:4096]:
        raise ImportRejected("unsupported_type")  # binary content
    for enc in ("utf-8-sig", "cp1252"):
        try:
            text = data.decode(enc)
        except UnicodeDecodeError:
            continue
        # Reject content that is mostly control characters (binary masquerading as text).
        ctrl = sum(1 for c in text[:4096] if ord(c) < 32 and c not in "\r\n\t\f")
        if ctrl > 20:
            raise ImportRejected("unsupported_type")
        return text
    raise ImportRejected("unsupported_type")


def _check_docx_container(data: bytes) -> None:
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as e:
        raise ImportRejected("invalid_file", kind="DOCX") from e
    with zf:
        infos = zf.infolist()
        if len(infos) > MAX_ZIP_ENTRIES:
            raise ImportRejected("unsafe_docx")
        names = {i.filename for i in infos}
        if "word/document.xml" not in names:
            raise ImportRejected("unsupported_type")
        total = 0
        for i in infos:
            lower = i.filename.lower()
            if lower.endswith("vbaproject.bin") or lower.endswith((".zip", ".docm", ".jar", ".exe")):
                raise ImportRejected("unsafe_docx")
            total += i.file_size
            if total > MAX_ZIP_EXPANDED:
                raise ImportRejected("unsafe_docx")
            if i.compress_size and i.file_size / i.compress_size > MAX_ZIP_RATIO and i.file_size > 1_000_000:
                raise ImportRejected("unsafe_docx")


def _docx_text(data: bytes) -> str:
    try:
        d = DocxDocument(io.BytesIO(data))
    except Exception as e:  # python-docx raises a variety of errors for malformed packages
        raise ImportRejected("invalid_file", kind="DOCX") from e
    lines: list[str] = [p.text for p in d.paragraphs]
    # Many resumes are laid out with tables; read cells row by row, skipping merged duplicates.
    for table in d.tables:
        for row in table.rows:
            seen: set[int] = set()
            for cell in row.cells:
                if id(cell._tc) in seen:
                    continue
                seen.add(id(cell._tc))
                lines.extend(p.text for p in cell.paragraphs)
    return "\n".join(lines)


def _pdf_text(data: bytes, max_pages: int) -> tuple[str, int]:
    try:
        pdf = fitz.open(stream=data, filetype="pdf")
    except Exception as e:
        raise ImportRejected("invalid_file", kind="PDF") from e
    with pdf:
        if pdf.needs_pass or pdf.is_encrypted:
            raise ImportRejected("encrypted_pdf")
        pages = pdf.page_count
        if pages == 0:
            raise ImportRejected("invalid_file", kind="PDF")
        parsed = min(pages, max_pages)
        text = "\n".join(pdf[i].get_text("text", sort=True) for i in range(parsed))
    if len(re.sub(r"\s+", "", text)) < MIN_CHARS_PER_PAGE * parsed:
        raise ImportRejected("scanned_pdf")
    return text, pages


def inspect_upload(data: bytes) -> Intake:
    settings = get_settings()
    if not data:
        raise ImportRejected("empty_file")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise ImportRejected("too_large", mb=settings.max_upload_mb)

    sniffed = _sniff(data)
    if sniffed == "pdf":
        text, pages = _pdf_text(data, settings.import_max_pdf_pages)
        kind = "pdf"
    elif sniffed == "zip":
        _check_docx_container(data)
        text, pages, kind = _docx_text(data), 0, "docx"
    else:
        text, pages, kind = _decode_text(data), 0, "txt"

    text = text.replace("\r\n", "\n").replace("\r", "\n")[:MAX_TEXT_CHARS]
    if len(text.strip()) < 20:
        raise ImportRejected("no_text")
    return Intake(kind=kind, text=text, page_count=pages)
