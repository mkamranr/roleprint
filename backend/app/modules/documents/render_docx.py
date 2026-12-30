"""DOCX rendering with python-docx: real headings, body-text contact details, no text boxes."""
from __future__ import annotations

import io

from docx import Document as DocxDocument
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

from app.modules.documents.document_model import SEP, Document, Section
from app.modules.documents.fonts import DOCX_FONTS
from app.modules.documents.render_pdf import LETTER_COUNTRIES

_DENSITY = {"compact": 0.75, "normal": 1.0, "spacious": 1.25}


def _rgb(hex_color: str) -> RGBColor:
    h = hex_color.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _bottom_border(paragraph, color: str = "D1D5DB", size: int = 6) -> None:
    """Rule under a paragraph; size in eighths of a point."""
    p_pr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), color)
    borders.append(bottom)
    p_pr.append(borders)


def _keep_with_next(paragraph) -> None:
    paragraph.paragraph_format.keep_with_next = True


def render_docx(doc: Document, *, country: str = "") -> bytes:
    st = doc.style
    font = DOCX_FONTS.get(st.get("font", "sans"), "Arial")
    size = float(st.get("body_size", 10)) + 0.5  # Word renders slightly smaller than PDF at same pt
    d = _DENSITY.get(st.get("density", "normal"), 1.0)
    accent = _rgb(st.get("accent", "#1D4ED8"))
    ink = _rgb("#111827")
    muted = _rgb("#4B5563")
    heading_kind = st.get("heading", "rule")
    center = st.get("header_align") == "center"

    out = DocxDocument()
    sec = out.sections[0]
    sec.orientation = WD_ORIENT.PORTRAIT
    if country.upper() in LETTER_COUNTRIES:
        sec.page_width, sec.page_height = Mm(215.9), Mm(279.4)
    else:
        sec.page_width, sec.page_height = Mm(210), Mm(297)
    margin = Mm(16 if st.get("density") == "compact" else 18)
    sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = margin
    content_width = sec.page_width - sec.left_margin - sec.right_margin

    normal = out.styles["Normal"]
    normal.font.name = font
    normal.font.size = Pt(size)
    normal.font.color.rgb = ink
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), font)
    normal.paragraph_format.space_after = Pt(2 * d)
    normal.paragraph_format.line_spacing = 1.1

    h1 = out.styles["Heading 1"]
    h1.font.name = font
    h1.font.size = Pt(size + 2)
    h1.font.bold = True
    h1.font.color.rgb = accent if "accent" in heading_kind else ink
    # Built-in heading styles use theme fonts, which take precedence over explicit names.
    rfonts = h1.element.rPr.rFonts
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        if rfonts.get(qn(attr)) is not None:
            del rfonts.attrib[qn(attr)]
    h1.paragraph_format.space_before = Pt(10 * d)
    h1.paragraph_format.space_after = Pt(3 * d)
    h1.paragraph_format.keep_with_next = True
    if "caps" in heading_kind:
        h1.font.all_caps = True

    # Header block lives in the document body (not Word headers) so ATS can read it.
    p = out.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
    r = p.add_run(doc.name)
    r.bold = True
    r.font.size = Pt(st.get("name_size", 24))
    p.paragraph_format.space_after = Pt(0)
    if doc.headline:
        p = out.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
        r = p.add_run(doc.headline)
        r.font.size = Pt(size + 2.5)
        r.font.color.rgb = accent
        p.paragraph_format.space_after = Pt(2)
    if doc.contact:
        p = out.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.LEFT
        r = p.add_run(SEP.join(doc.contact))
        r.font.color.rgb = muted
        r.font.size = Pt(size - 0.5)
        p.paragraph_format.space_after = Pt(6 * d)
    if doc.layout != "sidebar" and "rule" not in heading_kind:
        # As in the PDF: headings without their own rule get an accent rule under the header instead.
        _bottom_border(p, st.get("accent", "#1D4ED8").lstrip("#").upper(), size=10)

    # Creative (sidebar) templates are linearized in DOCX: sidebar sections follow the main content.
    sections: list[Section] = list(doc.sections)
    if doc.layout == "sidebar":
        side = set(st.get("sidebar_sections", []))
        sections = [s for s in sections if s.type not in side] + [s for s in sections if s.type in side]

    for section in sections:
        hp = out.add_paragraph(section.title, style="Heading 1")
        if "rule" in heading_kind:
            _bottom_border(hp)
        if section.text:
            out.add_paragraph(section.text)
        for line in section.lines:
            out.add_paragraph(line)
        for e in section.entries:
            tp = out.add_paragraph()
            tp.paragraph_format.tab_stops.add_tab_stop(content_width, WD_TAB_ALIGNMENT.RIGHT)
            tp.paragraph_format.space_before = Pt(3 * d)
            tp.paragraph_format.space_after = Pt(0)
            rr = tp.add_run(e.heading)
            rr.bold = True
            if e.dates:
                dr = tp.add_run("\t" + e.dates)
                dr.font.color.rgb = muted
            _keep_with_next(tp)
            if e.subheading:
                sp = out.add_paragraph()
                sr = sp.add_run(e.subheading)
                sr.italic = True
                sr.font.color.rgb = muted
                _keep_with_next(sp)
            if e.text:
                txt = out.add_paragraph(e.text)
                if e.bullets:
                    _keep_with_next(txt)
            # Same page-break rules as the PDF: a bullet is never split, short entries (up to three bullets)
            # stay whole, and tools and link lines stay with the last bullet. Long entries may break between
            # bullets.
            for i, b in enumerate(e.bullets):
                bp = out.add_paragraph(b, style="List Bullet")
                bp.paragraph_format.space_after = Pt(1.5 * d)
                bp.paragraph_format.keep_together = True
                last = i == len(e.bullets) - 1
                if (not last and len(e.bullets) <= 3) or (last and (e.tags or e.url)):
                    _keep_with_next(bp)
            if e.tags:
                tg = out.add_paragraph()
                tr = tg.add_run(e.tags)
                tr.font.color.rgb = muted
                tr.font.size = Pt(size - 0.5)
                if e.url:
                    _keep_with_next(tg)
            if e.url:
                up = out.add_paragraph()
                ur = up.add_run(e.url)
                ur.font.color.rgb = muted
                ur.font.size = Pt(size - 0.5)

    props = out.core_properties
    props.title = f"{doc.name} — Resume" if doc.name else "Resume"
    props.author = doc.name or "Roleprint user"
    props.comments = "Created with Roleprint"
    buf = io.BytesIO()
    out.save(buf)
    return buf.getvalue()
