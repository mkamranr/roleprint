"""Deterministic, text-based PDF rendering with ReportLab (never screenshots)."""
from __future__ import annotations

import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Frame,
    FrameBreak,
    HRFlowable,
    KeepTogether,
    NextPageTemplate,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from app.modules.documents.document_model import SEP, Document, Entry, Section
from app.modules.documents.fonts import resolve

_DENSITY = {"compact": 0.75, "normal": 1.0, "spacious": 1.25}
LETTER_COUNTRIES = {"US", "CA"}


def _e(text: str) -> str:
    return escape(text or "").replace("\n", "<br/>")


class _Styles:
    def __init__(self, doc: Document):
        st = doc.style
        reg, bold, ital = resolve(st.get("font", "sans"))
        self.bold = bold
        self.accent = colors.HexColor(st.get("accent", "#1D4ED8"))
        self.ink = colors.HexColor("#111827")
        self.muted = colors.HexColor("#4B5563")
        size = float(st.get("body_size", 10))
        d = _DENSITY.get(st.get("density", "normal"), 1.0)
        self.d = d
        self.heading_kind = st.get("heading", "rule")
        align = TA_CENTER if st.get("header_align") == "center" else TA_LEFT
        self.name = ParagraphStyle(
            "name", fontName=bold, fontSize=st.get("name_size", 24), leading=st.get("name_size", 24) * 1.15,
            textColor=self.ink, alignment=align, spaceAfter=2,
        )
        self.headline = ParagraphStyle(
            "headline", fontName=reg, fontSize=size + 2.5, leading=(size + 2.5) * 1.3,
            textColor=self.accent, alignment=align, spaceAfter=3,
        )
        self.contact = ParagraphStyle(
            "contact", fontName=reg, fontSize=size - 0.5, leading=(size - 0.5) * 1.35, textColor=self.muted,
            alignment=align, spaceAfter=8 * d,
        )
        heading_color = self.accent if "accent" in self.heading_kind else self.ink
        self.section = ParagraphStyle(
            "section", fontName=bold, fontSize=size + 2, leading=(size + 2) * 1.25, textColor=heading_color,
            spaceBefore=9 * d, spaceAfter=3 * d,
        )
        self.body = ParagraphStyle(
            "body", fontName=reg, fontSize=size, leading=size * 1.38, textColor=self.ink, spaceAfter=2 * d
        )
        self.entry_title = ParagraphStyle("entry_title", parent=self.body, fontName=bold, spaceAfter=0)
        self.dates = ParagraphStyle("dates", parent=self.body, alignment=TA_RIGHT, textColor=self.muted, spaceAfter=0)
        self.sub = ParagraphStyle("sub", parent=self.body, fontName=ital, textColor=self.muted, spaceAfter=2 * d)
        self.bullet = ParagraphStyle(
            "bullet", parent=self.body, leftIndent=12, bulletIndent=2, spaceAfter=1.5 * d,
        )
        self.tags = ParagraphStyle("tags", parent=self.body, fontSize=size - 0.5, textColor=self.muted)


def _section_heading(sec: Section, s: _Styles, width: float) -> list:
    title = sec.title.upper() if "caps" in s.heading_kind else sec.title
    out: list = [Paragraph(_e(title), s.section)]
    if "rule" in s.heading_kind:
        out.append(HRFlowable(width=width, thickness=0.7, color=colors.HexColor("#D1D5DB"), spaceBefore=0,
                              spaceAfter=4 * s.d))
    return out


def _entry_flowables(e: Entry, s: _Styles, width: float) -> list[list]:
    """Return blocks, each kept together: heading + metadata + first bullet, then one block per further bullet
    (the last one carrying tools and link). Entries with up to three bullets are a single block."""
    head: list = []
    if e.heading or e.dates:
        if e.dates:
            t = Table(
                [[Paragraph(_e(e.heading), s.entry_title), Paragraph(_e(e.dates), s.dates)]],
                colWidths=[width * 0.7, width * 0.3],
            )
            t.setStyle(TableStyle([
                ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]))
            head.append(t)
        else:
            head.append(Paragraph(_e(e.heading), s.entry_title))
    if e.subheading:
        head.append(Paragraph(_e(e.subheading), s.sub))
    if e.text:
        head.append(Paragraph(_e(e.text), s.body))
    bullets = [Paragraph(_e(b), s.bullet, bulletText="•") for b in e.bullets]
    if bullets:
        head.append(bullets[0])
    blocks: list[list] = [head]
    blocks.extend([b] for b in bullets[1:])
    # Tools and link lines stay with the last bullet rather than starting a page on their own.
    if e.tags:
        blocks[-1].append(Paragraph(_e(e.tags), s.tags))
    if e.url:
        blocks[-1].append(Paragraph(_e(e.url), s.tags))
    # A long entry may break between bullets (otherwise one that doesn't fit leaves a big gap at the bottom
    # of the page); short entries are kept whole.
    if len(bullets) <= 3:
        blocks = [[f for b in blocks for f in b]]
    blocks[-1].append(Spacer(1, 4 * s.d))
    return blocks


def _section_flowables(sec: Section, s: _Styles, width: float) -> list:
    heading = _section_heading(sec, s, width)
    body_blocks: list[list] = []
    if sec.text:
        body_blocks.append([Paragraph(_e(sec.text), s.body)])
    for line in sec.lines:
        body_blocks.append([Paragraph(_e(line), s.body)])
    for e in sec.entries:
        body_blocks.extend(_entry_flowables(e, s, width))
    out: list = [CondPageBreak(30 * mm)]
    if body_blocks:
        # Keep the heading with the first block so headings are never orphaned.
        out.append(KeepTogether(heading + body_blocks[0]))
        for b in body_blocks[1:]:
            out.append(KeepTogether(b) if len(b) > 1 else b[0])
    return out


def render_pdf(doc: Document, *, country: str = "") -> bytes:
    buf = io.BytesIO()
    pagesize = LETTER if country.upper() in LETTER_COUNTRIES else A4
    margin = 16 * mm if doc.style.get("density") == "compact" else 18 * mm
    pw, ph = pagesize
    s = _Styles(doc)

    base = BaseDocTemplate(
        buf, pagesize=pagesize, leftMargin=margin, rightMargin=margin, topMargin=margin, bottomMargin=margin,
        title=f"{doc.name} — Resume" if doc.name else "Resume", author=doc.name or "Roleprint user",
        subject=doc.headline, creator="Roleprint",
    )
    full_w = pw - 2 * margin
    full = Frame(margin, margin, full_w, ph - 2 * margin, id="full", leftPadding=0, rightPadding=0,
                 topPadding=0, bottomPadding=0)

    header = [Paragraph(_e(doc.name), s.name)]
    if doc.headline:
        header.append(Paragraph(_e(doc.headline), s.headline))
    if doc.contact:
        header.append(Paragraph(_e(SEP.join(doc.contact)), s.contact))

    story: list = []
    if doc.layout == "sidebar":
        side_keys = set(doc.style.get("sidebar_sections", []))
        side_w = full_w * 0.30
        gap = 7 * mm
        main_w = full_w - side_w - gap
        header_h = 34 * mm
        head_frame = Frame(margin, ph - margin - header_h, full_w, header_h, id="head", leftPadding=0,
                           rightPadding=0, topPadding=0, bottomPadding=0)
        side_frame = Frame(margin, margin, side_w, ph - 2 * margin - header_h, id="side", leftPadding=0,
                           rightPadding=0, topPadding=0, bottomPadding=0)
        main_frame = Frame(margin + side_w + gap, margin, main_w, ph - 2 * margin - header_h, id="main",
                           leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        base.addPageTemplates([
            PageTemplate(id="first", frames=[head_frame, side_frame, main_frame]),
            PageTemplate(id="later", frames=[full]),
        ])
        story += [NextPageTemplate("later"), *header, FrameBreak()]
        for sec in doc.sections:
            if sec.type in side_keys:
                story += _section_flowables(sec, s, side_w)
        story.append(FrameBreak())
        for sec in doc.sections:
            if sec.type not in side_keys:
                story += _section_flowables(sec, s, main_w)
    else:
        base.addPageTemplates([PageTemplate(id="page", frames=[full])])
        story += header
        if "rule" not in s.heading_kind:
            story.append(HRFlowable(width=full_w, thickness=1.2, color=s.accent, spaceAfter=2))
        for sec in doc.sections:
            story += _section_flowables(sec, s, full_w)

    base.build(story)
    return buf.getvalue()
