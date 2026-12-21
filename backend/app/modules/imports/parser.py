"""Conservative, rule-based resume parser (spec §11.3).

Produces *candidates*, never saved data. Each candidate carries a confidence level and the source
snippet it came from so the user can judge it during review. Anything we cannot place confidently
is returned as unassigned text rather than guessed into a field.
"""
from __future__ import annotations

import re
from typing import Any

HIGH, MEDIUM, LOW = "high", "medium", "low"

# ------------------------------------------------------------------ section headings
_HEADINGS: dict[str, tuple[str, ...]] = {
    "summary": ("summary", "professional summary", "profile", "professional profile", "about me", "about",
                "objective", "career objective", "career summary", "executive summary", "personal statement"),
    "experience": ("experience", "work experience", "professional experience", "employment", "employment history",
                   "work history", "career history", "relevant experience", "professional background",
                   "experience and employment"),
    "education": ("education", "academic background", "education and training", "academic qualifications",
                  "qualifications", "education and qualifications", "academic history"),
    "skills": ("skills", "technical skills", "core competencies", "key skills", "competencies", "expertise",
               "areas of expertise", "technologies", "tools", "skills and tools", "core skills", "skill set",
               "technical expertise", "tools and technologies"),
    "projects": ("projects", "key projects", "personal projects", "selected projects", "project experience",
                 "side projects"),
    "certifications": ("certifications", "certificates", "licenses and certifications", "licences and certifications",
                       "professional certifications", "certifications and licenses", "courses and certifications",
                       "training and certifications"),
    "languages": ("languages", "language skills", "language proficiency"),
    "awards": ("awards", "honors", "honours", "awards and honors", "awards and honours", "achievements and awards"),
    "publications": ("publications", "selected publications", "papers"),
    "volunteering": ("volunteering", "volunteer experience", "volunteer work", "community involvement",
                     "volunteering and leadership"),
    "other": ("interests", "hobbies", "references", "additional information", "personal details", "personal information",
              "activities", "extracurricular activities", "other"),
}
_HEADING_LOOKUP = {syn: key for key, syns in _HEADINGS.items() for syn in syns}

_BULLET_RE = re.compile(r"^\s*(?:[•▪●◦‣∙·*■□➢►▶✓✔-]|–|—|\d{1,2}[.)])\s*")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?<![\w/])(\+?\d[\d\s().-]{6,}\d)(?![\w/])")
_LINKEDIN_RE = re.compile(r"(?:https?://)?(?:[a-z]{2,3}\.)?linkedin\.com/in/[A-Za-z0-9_%-]+/?", re.I)
_GITHUB_RE = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_-]+/?", re.I)
_URL_RE = re.compile(r"(?:https?://|www\.)[^\s|,;]+", re.I)
_SPLIT_RE = re.compile(r"\s*(?:\||•|·|▪|\t|\s{3,}|\s[–—-]\s)\s*")

_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_DATE = rf"(?:{_MONTH}\s*,?\s*(?:19|20)\d{{2}}|(?:0?[1-9]|1[0-2])\s*[/.-]\s*(?:19|20)\d{{2}}|(?:19|20)\d{{2}}\s*[/.-]\s*(?:0?[1-9]|1[0-2])(?!\d)|(?:19|20)\d{{2}})"
_CURRENT = r"(?:present|current|now|today|ongoing|to date)"
_RANGE_RE = re.compile(rf"(?P<start>{_DATE})\s*(?:–|—|-|to|until|till)\s*(?P<end>{_DATE}|{_CURRENT})", re.I)
_SINGLE_DATE_RE = re.compile(rf"(?P<d>{_DATE})", re.I)

_DEGREE_RE = re.compile(
    r"\b(bachelor|master|b\.?\s?sc|m\.?\s?sc|b\.?\s?a\b|m\.?\s?a\b|mba|ph\.?\s?d|doctor|diploma|associate|b\.?\s?eng|"
    r"m\.?\s?eng|b\.?\s?tech|m\.?\s?tech|b\.?\s?com|llb|llm|bba|certificate|high school|a-levels?|gcse|baccalaureate|"
    r"hnd|hnc|foundation degree|b\.?\s?des|m\.?\s?des|bfa|mfa|b\.?s\.?|m\.?s\.?|b\.?e\.?|m\.?phil|ed\.?d)(?![a-z])", re.I)
_TITLE_WORD_RE = re.compile(
    r"\b(engineer|developer|designer|manager|analyst|lead|director|consultant|intern|specialist|officer|architect|"
    r"scientist|head|coordinator|assistant|associate|administrator|technician|accountant|advisor|adviser|teacher|"
    r"lecturer|researcher|nurse|editor|writer|producer|owner|founder|president|executive|representative|supervisor|"
    r"programmer|strategist|marketer|recruiter|trainee|apprentice|vp|cto|ceo|cfo|coo)\b", re.I)
_COMPANY_RE = re.compile(
    r"\b(ltd|limited|inc|llc|llp|plc|gmbh|b\.?v\.?|corp|corporation|company|co\.|group|technologies|solutions|labs|"
    r"systems|bank|agency|consulting|partners|holdings|university|hospital|ministry|authority|studio|s\.?a\.?|ag)\b", re.I)
_INSTITUTION_RE = re.compile(r"\b(universit|college|institute|school|academy|polytechnic|conservatoire|ecole|hochschule)", re.I)
_LOCATION_HINT_RE = re.compile(
    r"\b(remote|hybrid|uae|usa|uk|united kingdom|united states|canada|germany|netherlands|australia|india|saudi arabia|"
    r"dubai|abu dhabi|london|riyadh|toronto|berlin|amsterdam|sydney|bangalore|mumbai|new york)\b", re.I)


def _cand(value: Any, confidence: str, source: str) -> dict:
    return {"value": value, "confidence": confidence, "source": source[:300]}


def _clip(s: str, n: int) -> str:
    return s.strip()[:n]


def _norm_heading(line: str) -> str | None:
    s = line.strip().strip(":").strip()
    if not s or len(s) > 45 or any(ch.isdigit() for ch in s):
        return None
    key = re.sub(r"\s+", " ", s.lower().replace("&", "and")).strip(" :-–—")
    return _HEADING_LOOKUP.get(key)


def _to_yyyymm(raw: str) -> str:
    raw = raw.strip().lower().rstrip(".")
    m = re.match(rf"({_MONTH})\s*,?\s*((?:19|20)\d{{2}})", raw)
    if m:
        return f"{m.group(2)}-{_MONTHS[m.group(1)[:3]]:02d}"
    m = re.match(r"(0?[1-9]|1[0-2])\s*[/.-]\s*((?:19|20)\d{2})", raw)
    if m:
        return f"{m.group(2)}-{int(m.group(1)):02d}"
    m = re.match(r"((?:19|20)\d{2})\s*[/.-]\s*(0?[1-9]|1[0-2])$", raw)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}"
    m = re.search(r"(?:19|20)\d{2}", raw)
    return m.group(0) if m else ""


def _parse_range(line: str) -> tuple[str, str, bool, str] | None:
    """Return (start, end, is_current, line_without_range) if the line holds a date range."""
    m = _RANGE_RE.search(line)
    if not m:
        return None
    start = _to_yyyymm(m.group("start"))
    end_raw = m.group("end")
    current = bool(re.fullmatch(_CURRENT, end_raw.strip(), re.I))
    end = "" if current else _to_yyyymm(end_raw)
    if end and start and end < start:
        return None
    rest = (line[: m.start()] + " " + line[m.end():]).strip(" ,|–—-()\t")
    return start, end, current, rest


def _is_bullet(line: str) -> bool:
    return bool(_BULLET_RE.match(line)) and not re.match(r"^\s*\d{4}", line)


def _strip_bullet(line: str) -> str:
    return _BULLET_RE.sub("", line, count=1).strip()


def _pieces(text: str) -> list[str]:
    parts = [p.strip(" ,") for p in _SPLIT_RE.split(text) if p and p.strip(" ,")]
    out: list[str] = []
    for p in parts:
        # "Engineer at Company" -> two pieces
        m = re.match(r"(.+?)\s+(?:at|@)\s+(.+)$", p)
        out.extend([m.group(1), m.group(2)] if m else [p])
    return out


def _looks_like_location(p: str) -> bool:
    return bool(_LOCATION_HINT_RE.search(p)) or bool(re.fullmatch(r"[A-Z][A-Za-z .'-]+,\s*[A-Z][A-Za-z .'-]+", p))


# ------------------------------------------------------------------ line preparation
def _prepare_lines(text: str) -> list[str]:
    raw = [re.sub(r"[  ]+", " ", ln).strip() for ln in text.split("\n")]
    lines: list[str] = []
    pending_bullet = False
    for ln in raw:
        if not ln:
            continue
        if re.fullmatch(r"[•▪●◦‣∙·*■➢►▶✓✔-]", ln):
            pending_bullet = True  # PDFs often put the bullet glyph on its own line
            continue
        if pending_bullet:
            ln = "• " + ln
            pending_bullet = False
        lines.append(ln)
    return lines


def _split_sections(lines: list[str]) -> tuple[list[str], list[dict]]:
    header: list[str] = []
    sections: list[dict] = []
    current: dict | None = None
    for ln in lines:
        key = _norm_heading(ln)
        if key:
            current = {"type": key, "heading": ln.strip(": "), "lines": []}
            sections.append(current)
        elif current is None:
            header.append(ln)
        else:
            current["lines"].append(ln)
    return header, sections


def _bullets_and_text(lines: list[str]) -> tuple[list[str], list[str]]:
    """Group bullet lines (joining wrapped continuations) and collect non-bullet text."""
    bullets: list[str] = []
    text: list[str] = []
    for ln in lines:
        if _is_bullet(ln):
            bullets.append(_strip_bullet(ln))
        elif bullets and (ln[:1].islower() or (not text and len(bullets[-1]) > 60 and not ln.endswith(":"))):
            bullets[-1] = f"{bullets[-1]} {ln}"
        else:
            text.append(ln)
    return [b for b in bullets if b], text


# ------------------------------------------------------------------ section parsers
def _parse_header(header: list[str], all_text: str) -> tuple[dict, list[str]]:
    prof: dict[str, dict] = {}
    leftovers: list[str] = []
    email = _EMAIL_RE.search(all_text)
    if email:
        prof["email"] = _cand(email.group(0).lower(), HIGH, email.group(0))
    li = _LINKEDIN_RE.search(all_text)
    if li:
        prof["linkedin"] = _cand(li.group(0).rstrip("/"), HIGH, li.group(0))
    gh = _GITHUB_RE.search(all_text)
    if gh:
        prof["github"] = _cand(gh.group(0).rstrip("/"), HIGH, gh.group(0))

    for ln in header[:12]:
        segments = _pieces(ln)
        rest: list[str] = []
        for seg in segments:
            if _EMAIL_RE.search(seg) or _LINKEDIN_RE.search(seg) or _GITHUB_RE.search(seg):
                continue
            ph = _PHONE_RE.search(seg)
            if ph and "phone" not in prof and len(re.sub(r"\D", "", ph.group(1))) >= 7:
                prof["phone"] = _cand(_clip(ph.group(1), 60), MEDIUM, seg)
                continue
            url = _URL_RE.search(seg)
            if url and "website" not in prof:
                prof["website"] = _cand(_clip(url.group(0), 500), LOW, seg)
                continue
            rest.append(seg)
        for seg in rest:
            words = seg.split()
            if ("full_name" not in prof and 2 <= len(words) <= 5 and not any(c.isdigit() for c in seg)
                    and all(w[:1].isupper() or w.isupper() for w in words if w.isalpha())):
                prof["full_name"] = _cand(_clip(seg.title() if seg.isupper() else seg, 200), MEDIUM, ln)
            elif "location" not in prof and _looks_like_location(seg) and len(seg) < 80:
                prof["location"] = _cand(_clip(seg, 200), LOW, ln)
            elif "headline" not in prof and "full_name" in prof and 2 <= len(seg) <= 120 and not seg.endswith("."):
                prof["headline"] = _cand(_clip(seg, 200), LOW, ln)
            else:
                leftovers.append(seg)
    leftovers.extend(header[12:])
    return prof, leftovers


def _role_blocks(lines: list[str]) -> list[dict]:
    """Split an experience-like section into role blocks anchored on date-range lines."""
    date_idx = [i for i, ln in enumerate(lines) if not _is_bullet(ln) and _parse_range(ln)]
    blocks: list[dict] = []
    if not date_idx:
        return blocks
    prev_end = 0
    starts: list[int] = []
    for i in date_idx:
        s = i
        # include up to two short, non-bullet header lines above the date line
        while s - 1 >= prev_end and i - (s - 1) <= 2 and not _is_bullet(lines[s - 1]) and len(lines[s - 1]) < 90:
            s -= 1
        starts.append(s)
        prev_end = i + 1
    for n, (s, i) in enumerate(zip(starts, date_idx)):
        end = starts[n + 1] if n + 1 < len(starts) else len(lines)
        start, stop, current, rest = _parse_range(lines[i])  # type: ignore[misc]
        head = [ln for ln in lines[s:i]] + ([rest] if rest else [])
        body = lines[i + 1:end]
        # A short non-bullet line directly after the date line is often the title or employer.
        while body and not _is_bullet(body[0]) and len(body[0]) < 70 and len(head) < 3 and not body[0].endswith("."):
            head.append(body.pop(0))
        blocks.append({"head": head, "body": body, "start": start, "end": stop, "current": current,
                       "first_line": s, "source": " / ".join(lines[s:min(end, i + 2)])})
    return blocks


def _parse_experience(lines: list[str], role_key: str = "title", org_key: str = "employer") -> tuple[list[dict], list[str]]:
    blocks = _role_blocks(lines)
    if not blocks:
        return [], lines
    out: list[dict] = []
    for b in blocks:
        pieces: list[str] = []
        for h in b["head"]:
            pieces.extend(_pieces(h))
        location = next((p for p in pieces if _looks_like_location(p)), "")
        names = [p for p in pieces if p != location]
        title = names[0] if names else ""
        org = names[1] if len(names) > 1 else ""
        certain_order = False
        if title and org:
            t_title, t_org = bool(_TITLE_WORD_RE.search(title)), bool(_COMPANY_RE.search(title))
            o_title, o_org = bool(_TITLE_WORD_RE.search(org)), bool(_COMPANY_RE.search(org))
            if (t_org or o_title) and not (t_title or o_org):
                title, org = org, title
                certain_order = True
            elif (t_title or o_org) and not (t_org or o_title):
                certain_order = True
        bullets, text = _bullets_and_text(b["body"])
        notes: list[str] = []
        if not org:
            notes.append("Employer could not be identified.")
        elif not certain_order:
            notes.append("Check that job title and employer are not swapped.")
        confidence = (HIGH if certain_order and b["start"] else MEDIUM) if title and org else LOW
        values = {
            role_key: _clip(title, 200), org_key: _clip(org, 200),
            "start_date": b["start"], "end_date": b["end"], "is_current": b["current"],
            "description": _clip(" ".join(text), 2000),
        }
        if role_key == "title":
            values["location"] = _clip(location, 200)
            values["bullets"] = [_clip(x, 600) for x in bullets[:30]]
        else:
            values["description"] = _clip(" ".join(text + bullets), 1000)
        out.append({"values": values, "confidence": confidence, "source": b["source"][:300], "notes": notes})
    # Lines before the first detected role are not attributable to any role.
    return out[:100], lines[: blocks[0]["first_line"]]


def _parse_education(lines: list[str]) -> tuple[list[dict], list[str]]:
    groups: list[list[str]] = []
    current: list[str] = []
    for ln in lines:
        starts_new = bool(_INSTITUTION_RE.search(ln) or _DEGREE_RE.search(ln))
        if starts_new and current and any(_INSTITUTION_RE.search(x) for x in current) and any(_DEGREE_RE.search(x) for x in current):
            groups.append(current)
            current = []
        elif starts_new and current and _INSTITUTION_RE.search(ln) and any(_INSTITUTION_RE.search(x) for x in current):
            groups.append(current)
            current = []
        current.append(ln)
    if current:
        groups.append(current)

    out: list[dict] = []
    leftovers: list[str] = []
    for g in groups:
        joined = " | ".join(g)
        inst = qual = field = ""
        start = end = ""
        rng = None
        for ln in g:
            rng = rng or _parse_range(ln)
        if rng:
            start, end = rng[0], rng[1]
        else:
            years = re.findall(r"(?:19|20)\d{2}", joined)
            end = years[-1] if years else ""
        for ln in g:
            clean = _RANGE_RE.sub("", ln)
            for p in _pieces(_strip_bullet(clean)):
                p = re.sub(r"\b(?:19|20)\d{2}\b", "", p).strip(" ,()–—-")
                if not p:
                    continue
                if not inst and _INSTITUTION_RE.search(p):
                    inst = p
                elif not qual and _DEGREE_RE.search(p):
                    qual = p
                    m = re.match(r"(.+?)\s+(?:in|of)\s+(.+)$", p, re.I)
                    if m and _DEGREE_RE.search(m.group(1)):
                        qual, field = m.group(1), m.group(2)
                    elif "," in p:
                        qual, field = [x.strip() for x in p.split(",", 1)]
        if not inst and not qual:
            leftovers.extend(g)
            continue
        if not inst:
            inst = qual
        out.append({
            "values": {"institution": _clip(inst, 200), "qualification": _clip(qual, 200),
                       "field_of_study": _clip(field, 200), "location": "", "start_date": start, "end_date": end,
                       "details": ""},
            "confidence": MEDIUM if inst and qual else LOW,
            "source": joined[:300],
            "notes": [] if qual else ["Qualification could not be identified."],
        })
    return out[:50], leftovers


def _parse_skills(lines: list[str]) -> list[dict]:
    out: list[dict] = []
    seen: set[str] = set()
    for ln in lines:
        body = _strip_bullet(ln)
        category = ""
        m = re.match(r"^([A-Za-z][A-Za-z /&+-]{1,40}):\s*(.+)$", body)
        if m:
            category, body = m.group(1).strip(), m.group(2)
        for tok in re.split(r"\s*[,;|•·▪]\s*|\s{2,}", body):
            tok = tok.strip(" .()")
            if not tok or len(tok) > 60 or len(tok.split()) > 5 or tok.lower() in seen:
                continue
            seen.add(tok.lower())
            out.append({"values": {"name": _clip(tok, 120), "category": _clip(category, 80)},
                        "confidence": HIGH, "source": ln[:300], "notes": []})
    return out[:200]


def _parse_languages(lines: list[str]) -> list[dict]:
    out: list[dict] = []
    for ln in lines:
        for tok in re.split(r"\s*[,;|•·]\s*", _strip_bullet(ln)):
            tok = tok.strip()
            if not tok:
                continue
            m = re.match(r"^([A-Za-z][A-Za-z ]{1,30}?)\s*(?:[(:–—-]\s*([^)]{1,40})\)?)?$", tok)
            if not m:
                continue
            out.append({"values": {"name": _clip(m.group(1), 80), "proficiency": _clip(m.group(2) or "", 40)},
                        "confidence": MEDIUM, "source": ln[:300], "notes": []})
    return out[:30]


def _parse_certifications(lines: list[str]) -> list[dict]:
    out: list[dict] = []
    for ln in lines:
        body = _strip_bullet(ln)
        date = ""
        m = _SINGLE_DATE_RE.search(body)
        if m:
            date = _to_yyyymm(m.group("d"))
            body = (body[: m.start()] + body[m.end():]).strip(" ,()–—-|")
        parts = _pieces(body)
        if not parts:
            continue
        out.append({"values": {"name": _clip(parts[0], 200), "issuer": _clip(parts[1] if len(parts) > 1 else "", 200),
                               "issue_date": date, "expiry_date": "", "credential_url": ""},
                    "confidence": MEDIUM if len(parts) > 1 else LOW, "source": ln[:300], "notes": []})
    return out[:100]


def _parse_projects(lines: list[str]) -> list[dict]:
    out: list[dict] = []
    cur: dict | None = None
    for ln in lines:
        if not _is_bullet(ln) and len(ln) < 80 and not ln.endswith("."):
            name_part = _pieces(_RANGE_RE.sub("", ln))
            cur = {"values": {"name": _clip(name_part[0] if name_part else ln, 200),
                              "role": _clip(name_part[1] if len(name_part) > 1 else "", 200),
                              "description": "", "technologies": [], "url": "", "start_date": "", "end_date": ""},
                   "confidence": LOW, "source": ln[:300], "notes": ["Check the project name and description."]}
            out.append(cur)
        elif cur is not None:
            d = cur["values"]["description"]
            cur["values"]["description"] = _clip(f"{d} {_strip_bullet(ln)}".strip(), 2000)
    return out[:100]


def _parse_titled(lines: list[str], key: str, extra: dict) -> list[dict]:
    out = []
    for ln in lines:
        body = _strip_bullet(ln)
        date = ""
        m = _SINGLE_DATE_RE.search(body)
        if m:
            date = _to_yyyymm(m.group("d"))
            body = (body[: m.start()] + body[m.end():]).strip(" ,()–—-|")
        if body:
            out.append({"values": {key: _clip(body, 300 if key == "title" else 200), "date": date, **extra},
                        "confidence": LOW, "source": ln[:300], "notes": []})
    return out[:50]


# ------------------------------------------------------------------ entry point
def parse_resume_text(text: str) -> dict:
    lines = _prepare_lines(text)
    header, sections = _split_sections(lines)
    profile, unassigned = _parse_header(header, "\n".join(lines[:40]))
    result: dict[str, Any] = {
        "version": 1,
        "profile": profile,
        "experiences": [], "education": [], "projects": [], "skills": [], "certifications": [],
        "languages": [], "awards": [], "publications": [], "volunteering": [],
        "sections": [{"type": s["type"], "heading": s["heading"], "lines": len(s["lines"])} for s in sections],
        "unassigned": [],
        "warnings": [],
    }
    for sec in sections:
        t, body = sec["type"], sec["lines"]
        if t == "summary":
            if body and "summary" not in profile:
                profile["summary"] = _cand(_clip(" ".join(_strip_bullet(x) for x in body), 3000), HIGH, sec["heading"])
            else:
                unassigned.extend(body)
        elif t == "experience":
            items, rest = _parse_experience(body)
            result["experiences"].extend(items)
            unassigned.extend(rest if items else body)
        elif t == "volunteering":
            items, rest = _parse_experience(body, role_key="role", org_key="organization")
            for it in items:
                it["values"] = {k: v for k, v in it["values"].items() if k in
                                ("role", "organization", "start_date", "end_date", "description")}
            result["volunteering"].extend(items)
            unassigned.extend(rest if items else body)
        elif t == "education":
            items, rest = _parse_education(body)
            result["education"].extend(items)
            unassigned.extend(rest)
        elif t == "skills":
            result["skills"].extend(_parse_skills(body))
        elif t == "languages":
            result["languages"].extend(_parse_languages(body))
        elif t == "certifications":
            result["certifications"].extend(_parse_certifications(body))
        elif t == "projects":
            result["projects"].extend(_parse_projects(body))
        elif t == "awards":
            result["awards"].extend(_parse_titled(body, "title", {"issuer": "", "description": ""}))
        elif t == "publications":
            result["publications"].extend(_parse_titled(body, "title", {"publisher": "", "url": ""}))
        else:
            unassigned.extend(body)

    if not sections:
        result["warnings"].append("No standard section headings were found, so only contact details could be detected.")
        unassigned = header[1:] if header else []
    if not result["experiences"] and any(s["type"] == "experience" for s in sections):
        result["warnings"].append("An experience section was found but no dated roles could be identified. Add roles manually.")
    result["unassigned"] = [u for u in unassigned if u.strip()][:300]
    return result
