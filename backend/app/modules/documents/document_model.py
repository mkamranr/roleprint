"""Semantic document model built from an immutable resume snapshot.

Both the DOCX and PDF renderers consume this model so their content and reading
order are identical. The browser preview mirrors the same rules in TypeScript
(frontend/src/features/resumes/preview/documentModel.ts).
"""
from __future__ import annotations

from dataclasses import dataclass, field

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
SEP = " | "


def fmt_date(v: str) -> str:
    if not v:
        return ""
    if len(v) == 7:
        return f"{MONTHS[int(v[5:7]) - 1]} {v[:4]}"
    return v


def fmt_range(start: str, end: str, current: bool = False) -> str:
    s, e = fmt_date(start), ("Present" if current else fmt_date(end))
    if s and e:
        return f"{s} – {e}"
    return s or e


@dataclass
class Entry:
    heading: str = ""          # e.g. "Senior AI Engineer"
    subheading: str = ""       # e.g. "Alpha Data Technologies, Abu Dhabi"
    dates: str = ""            # e.g. "Jan 2019 – Present"
    text: str = ""
    bullets: list[str] = field(default_factory=list)
    tags: str = ""             # e.g. "Technologies: Python, PyTorch"
    url: str = ""


@dataclass
class Section:
    key: str
    type: str
    title: str
    text: str = ""
    lines: list[str] = field(default_factory=list)   # compact sections (skills, languages)
    entries: list[Entry] = field(default_factory=list)


@dataclass
class Document:
    name: str
    headline: str
    contact: list[str]
    sections: list[Section]
    template: dict
    style: dict

    @property
    def layout(self) -> str:
        return self.style.get("layout", "single")


def _entry(sec_type: str, it: dict) -> Entry:
    title, sub = it.get("title", ""), it.get("subtitle", "")
    loc = it.get("location", "")
    dates = fmt_range(it.get("start_date", ""), it.get("end_date", ""), it.get("is_current", False))
    techs = ", ".join(it.get("technologies") or [])
    if sec_type in ("experience", "volunteering", "education"):
        subheading = ", ".join(x for x in (sub, loc) if x)
    else:
        subheading = sub
    tags = f"Technologies: {techs}" if techs else ""
    return Entry(
        heading=title, subheading=subheading, dates=dates, text=it.get("text", ""),
        bullets=list(it.get("bullets") or []), tags=tags, url=it.get("url", ""),
    )


def _skill_lines(items: list[dict]) -> list[str]:
    groups: dict[str, list[str]] = {}
    for it in items:
        groups.setdefault(it.get("subtitle") or "", []).append(it.get("title", ""))
    if list(groups) == [""]:
        return [", ".join(groups[""])]
    return [f"{cat or 'Other'}: {', '.join(names)}" for cat, names in groups.items()]


def build_document(content: dict, template: dict, style_overrides: dict | None = None) -> Document:
    style = dict(template["style"])
    for k, v in (style_overrides or {}).items():
        if v:
            style[k] = v
    h = content.get("header", {})
    contact = [x for x in (h.get("email"), h.get("phone"), h.get("location")) if x]
    contact += [link["url"].replace("https://", "").replace("http://", "") for link in h.get("links", [])]
    sections: list[Section] = []
    for s in content.get("sections", []):
        if not s.get("visible", True):
            continue
        items = [it for it in s.get("items", []) if it.get("visible", True)]
        sec = Section(key=s["id"], type=s["type"], title=s.get("title") or s["type"].title(), text=s.get("text", ""))
        if s["type"] == "skills":
            sec.lines = _skill_lines(items) if items else []
        elif s["type"] == "languages":
            sec.lines = [", ".join(
                f"{it['title']} ({it['subtitle']})" if it.get("subtitle") else it["title"] for it in items
            )] if items else []
        else:
            sec.entries = [_entry(s["type"], it) for it in items]
        if not (sec.text or sec.lines or sec.entries):
            continue  # never render empty headings
        sections.append(sec)
    return Document(
        name=h.get("full_name", ""), headline=h.get("headline", ""), contact=contact,
        sections=sections, template=template, style=style,
    )


def document_plain_text(doc: Document) -> str:
    """Expected reading-order text, used for the plain-text preview and validation."""
    out = [doc.name, doc.headline, SEP.join(doc.contact), ""]
    for sec in doc.sections:
        out.append(sec.title.upper())
        if sec.text:
            out.append(sec.text)
        out.extend(sec.lines)
        for e in sec.entries:
            out.append(" — ".join(x for x in (e.heading, e.subheading) if x) + (f"  ({e.dates})" if e.dates else ""))
            if e.text:
                out.append(e.text)
            out.extend(f"• {b}" for b in e.bullets)
            if e.tags:
                out.append(e.tags)
        out.append("")
    return "\n".join(out).strip() + "\n"
