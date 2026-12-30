"""Rule-based job description analysis (JOB-02): requirements, priority, terms, years, degree, seniority."""
from __future__ import annotations

import re

from app.modules.jobmatch.lexicon import build_matcher, find_terms

_SECTION_CUES: list[tuple[str, re.Pattern]] = [
    ("preferred", re.compile(r"\b(nice[\s-]to[\s-]have|preferred|bonus|desirable|plus(es)?|ideally|good to have|"
                             r"would be great|additional qualifications)\b", re.I)),
    ("required", re.compile(r"\b(requirements?|qualifications?|must[\s-]haves?|what you('ll)? (need|bring)|"
                            r"you (have|bring|are)|about you|who you are|skills|experience required|essential|"
                            r"what we('re)? look(ing)? for|minimum)\b", re.I)),
    ("responsibilities", re.compile(r"\b(responsibilities|what you('ll)? do|the role|duties|your role|"
                                    r"day[\s-]to[\s-]day|in this role|key tasks|you will)\b", re.I)),
    ("context", re.compile(r"\b(about (us|the company|the team)|benefits|perks|what we offer|why join|"
                           r"compensation|salary|equal opportunity|diversity|how to apply)\b", re.I)),
]
_PREFERRED_INLINE = re.compile(r"\b(preferred|nice to have|a plus|is a plus|bonus|desirable|ideally|advantage(ous)?)\b", re.I)
_YEARS_RE = re.compile(r"(\d{1,2})\s*\+?\s*(?:[-–to]+\s*\d{1,2}\s*)?(?:\+\s*)?years?", re.I)
_DEGREES = [
    ("phd", re.compile(r"\b(ph\.?\s?d|doctorate|doctoral)\b", re.I)),
    ("master", re.compile(r"\b(master'?s?|msc|m\.sc|mba|m\.s\.|ms degree|postgraduate)\b", re.I)),
    ("bachelor", re.compile(r"\b(bachelor'?s?|bsc|b\.sc|b\.s\.|ba degree|undergraduate degree|university degree|"
                            r"degree in|college degree)\b", re.I)),
]
_SENIORITY = [
    ("executive", re.compile(r"\b(chief|vp|vice president|head of|director)\b", re.I)),
    ("lead", re.compile(r"\b(lead|principal|staff|architect|manager)\b", re.I)),
    ("senior", re.compile(r"\b(senior|sr\.?)\b", re.I)),
    ("junior", re.compile(r"\b(junior|jr\.?|graduate|entry[\s-]level|intern(ship)?|trainee)\b", re.I)),
]
_BULLET = re.compile(r"^\s*(?:[•▪●◦‣∙·*■➢►▶✓✔-]|–|—|\d{1,2}[.)])\s*")
_STOP = set("""a an and are as at be by for from has have in is it its of on or our that the their this to we will with
you your who what which into across within using use able ability strong excellent good great proven experience
experienced work working team teams role skills knowledge understanding including etc years year plus least""".split())


def _heading_kind(line: str) -> str | None:
    s = line.strip().rstrip(":").strip()
    if not s or len(s) > 60 or s.endswith("."):
        return None
    # A heading is short and either ends with ":" or is title/upper-cased without much punctuation.
    looks_heading = line.strip().endswith(":") or s.isupper() or (len(s.split()) <= 7 and s[:1].isupper() and not _BULLET.match(line))
    if not looks_heading:
        return None
    for kind, pat in _SECTION_CUES:
        if pat.search(s):
            return kind
    return None


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.;])\s+(?=[A-Z])", text)
    return [p.strip() for p in parts if len(p.strip()) > 3]


def significant_words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z][a-z+#.-]{2,}", text.lower()) if w not in _STOP}


def analyze_job_description(jd_text: str, title: str = "", extra_terms: tuple[str, ...] = (),
                            extra_aliases: dict[str, tuple[str, ...]] | None = None) -> dict:
    matcher = build_matcher(extra_terms, extra_aliases)
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in jd_text.replace("\r", "").split("\n")]
    lines = [ln for ln in lines if ln]

    context_cue = _SECTION_CUES[-1][1]
    has_headings = any(_heading_kind(ln) for ln in lines)
    section = "unknown"
    raw_items: list[tuple[str, str, bool]] = []  # (section, text, is_bullet)
    for ln in lines:
        kind = _heading_kind(ln)
        if kind:
            section = kind
            # "Requirements: Python, SQL" — keep the inline remainder as an item
            rest = ln.split(":", 1)[1].strip() if ":" in ln else ""
            if rest:
                raw_items.append((section, rest, False))
            continue
        # Inline context paragraphs such as "About us: …" or "Benefits: …" are not requirements.
        head = ln.split(":", 1)[0] if ":" in ln[:40] else ""
        if head and context_cue.search(head):
            section = "context"
            continue
        is_bullet = bool(_BULLET.match(ln))
        text = _BULLET.sub("", ln).strip()
        if not text:
            continue
        if is_bullet or len(text) <= 220:
            raw_items.append((section, text, is_bullet))
        else:
            raw_items.extend((section, s, False) for s in _split_sentences(text))

    requirements: list[dict] = []
    responsibilities: list[str] = []
    for sec, text, is_bullet in raw_items:
        if sec == "context":
            continue
        terms = find_terms(text, matcher)
        years_m = _YEARS_RE.search(text)
        years = int(years_m.group(1)) if years_m and re.search(r"experience|years", text, re.I) else None
        degree = next((lvl for lvl, pat in _DEGREES if pat.search(text)), None)
        if sec == "responsibilities":
            responsibilities.append(text)
            continue
        if sec == "unknown" and (has_headings or not is_bullet) and not (years or degree) and \
                (has_headings or not terms):
            # Intro text before the first heading (title, company blurb) is context, not a requirement.
            # Without any headings, only bullets naming a skill, years or a degree count as requirements.
            responsibilities.append(text)
            continue
        priority = "preferred" if sec == "preferred" or _PREFERRED_INLINE.search(text) else "required"
        kind = "years" if years is not None else "skill" if terms else "degree" if degree else "general"
        requirements.append({
            "id": f"r{len(requirements) + 1}", "text": text[:400], "priority": priority, "kind": kind,
            "terms": terms[:12], "years": years, "degree": degree,
        })

    head = f"{title}\n{jd_text[:600]}"
    seniority = next((lvl for lvl, pat in _SENIORITY if pat.search(title or "")), None) \
        or next((lvl for lvl, pat in _SENIORITY if pat.search(head)), None) or "unspecified"

    keyword_counts: dict[str, int] = {}
    for t in find_terms(jd_text, matcher):
        keyword_counts[t] = len(re.findall(re.escape(t), jd_text, re.I)) or 1
    return {
        "title": title,
        "seniority": seniority,
        "requirements": requirements[:80],
        "responsibilities": responsibilities[:60],
        "keywords": sorted(keyword_counts, key=lambda k: -keyword_counts[k])[:60],
    }
