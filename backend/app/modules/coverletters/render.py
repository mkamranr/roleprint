"""Text-based PDF and DOCX rendering for cover letters, styled to match the chosen resume template."""
from __future__ import annotations

import io
from xml.sax.saxutils import escape

from docx import Document as DocxDocument
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer

from app.modules.documents.fonts import DOCX_FONTS, resolve
from app.modules.documents.render_pdf import LETTER_COUNTRIES

SEP = "  |  "


def _contact(c: dict) -> str:
    s = c.get("sender", {})
    return SEP.join(x for x in (s.get("email"), s.get("phone"), s.get("location")) if x)


def _recipient_lines(c: dict) -> list[str]:
    r = c.get("recipient", {})
    return [x for x in (r.get("name"), r.get("title"), r.get("company"), r.get("location")) if x]


def plain_text(c: dict) -> str:
    parts = [c.get("sender", {}).get("full_name", ""), _contact(c), "", c.get("date", ""), "",
             *_recipient_lines(c), "", c.get("greeting", "")]
    for p in c.get("paragraphs", []):
        parts += ["", p]
    parts += ["", c.get("closing", ""), c.get("signature", "")]
    return "\n".join(parts).strip() + "\n"


def render_pdf(c: dict, style: dict, country: str = "") -> bytes:
    buf = io.BytesIO()
    pagesize = LETTER if country.upper() in LETTER_COUNTRIES else A4
    reg, bold, _ = resolve(style.get("font", "sans"))
    accent = colors.HexColor(style.get("accent", "#1D4ED8"))
    ink, muted = colors.HexColor("#111827"), colors.HexColor("#4B5563")
    size = float(style.get("body_size", 10)) + 1
    name = c.get("sender", {}).get("full_name", "")
    doc = SimpleDocTemplate(buf, pagesize=pagesize, leftMargin=22 * mm, rightMargin=22 * mm, topMargin=20 * mm,
                            bottomMargin=20 * mm, title=f"{name} — Cover letter" if name else "Cover letter",
                            author=name or "Roleprint user", creator="Roleprint")
    body = ParagraphStyle("body", fontName=reg, fontSize=size, leading=size * 1.45, textColor=ink, spaceAfter=size * 0.9)
    tight = ParagraphStyle("tight", parent=body, spaceAfter=0)
    e = lambda t: escape(t or "")  # noqa: E731

    story: list = []
    if name:
        story.append(Paragraph(e(name), ParagraphStyle("name", fontName=bold, fontSize=20, leading=24, textColor=ink)))
    if _contact(c):
        story.append(Paragraph(e(_contact(c)), ParagraphStyle("contact", parent=tight, textColor=muted, fontSize=size - 1)))
    story += [Spacer(1, 4), HRFlowable(width="100%", thickness=1, color=accent, spaceBefore=4, spaceAfter=14)]
    if c.get("date"):
        story += [Paragraph(e(c["date"]), body)]
    rec = _recipient_lines(c)
    for i, line in enumerate(rec):
        story.append(Paragraph(e(line), tight if i < len(rec) - 1 else body))
    if c.get("greeting"):
        story.append(Paragraph(e(c["greeting"]), body))
    for p in c.get("paragraphs", []):
        story.append(Paragraph(e(p).replace("\n", "<br/>"), body))
    if c.get("closing"):
        story += [Paragraph(e(c["closing"]), tight), Spacer(1, 18)]
    if c.get("signature"):
        story.append(Paragraph(e(c["signature"]), ParagraphStyle("sig", parent=body, fontName=bold)))
    doc.build(story)
    return buf.getvalue()


def render_docx(c: dict, style: dict, country: str = "") -> bytes:
    font = DOCX_FONTS.get(style.get("font", "sans"), "Calibri")
    h = style.get("accent", "#1D4ED8").lstrip("#")
    accent = RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    size = float(style.get("body_size", 10)) + 1.5
    out = DocxDocument()
    sec = out.sections[0]
    sec.page_width, sec.page_height = (Mm(215.9), Mm(279.4)) if country.upper() in LETTER_COUNTRIES else (Mm(210), Mm(297))
    sec.left_margin = sec.right_margin = Mm(22)
    sec.top_margin = sec.bottom_margin = Mm(20)
    normal = out.styles["Normal"]
    normal.font.name = font
    normal.font.size = Pt(size)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), font)
    normal.paragraph_format.space_after = Pt(size * 0.9)
    normal.paragraph_format.line_spacing = 1.15
    name = c.get("sender", {}).get("full_name", "")
    out.core_properties.title = f"{name} — Cover letter" if name else "Cover letter"
    out.core_properties.author = name or "Roleprint user"

    def para(text: str, *, bold: bool = False, after: float | None = None, color: RGBColor | None = None, pt: float | None = None):
        p = out.add_paragraph()
        run = p.add_run(text)
        run.bold = bold
        if color is not None:
            run.font.color.rgb = color
        if pt is not None:
            run.font.size = Pt(pt)
        if after is not None:
            p.paragraph_format.space_after = Pt(after)
        return p

    if name:
        para(name, bold=True, pt=20, after=0)
    if _contact(c):
        para(_contact(c), after=14, color=accent)
    if c.get("date"):
        para(c["date"])
    rec = _recipient_lines(c)
    for i, line in enumerate(rec):
        para(line, after=0 if i < len(rec) - 1 else None)
    if c.get("greeting"):
        para(c["greeting"])
    for p in c.get("paragraphs", []):
        para(p)
    if c.get("closing"):
        para(c["closing"], after=22)
    if c.get("signature"):
        para(c["signature"], bold=True)
    buf = io.BytesIO()
    out.save(buf)
    return buf.getvalue()
