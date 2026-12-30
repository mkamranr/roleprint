"""Quality Lab (spec §2.6, QA-01…09): deterministic resume checks.

Every check is a plain function of the resume content plus optional context (template, country pack,
Career DNA, a saved job analysis). Results are guidance only: wording never claims ATS success or a
hiring outcome, and status is always paired with a text label in the UI.
"""
from __future__ import annotations

import re
from collections import Counter

from app.modules.jobmatch.lexicon import term_pattern
from app.modules.resumes.schemas import DEFAULT_TITLES

GROUPS = ["content", "dates", "headings", "layout", "repetition", "readability", "claims", "country", "keywords"]
GROUP_LABELS = {
    "content": "Content", "dates": "Dates", "headings": "Headings", "layout": "Layout risk",
    "repetition": "Repetition", "readability": "Readability", "claims": "Evidence", "country": "Country conventions",
    "keywords": "Job keywords",
}

# Standard heading synonyms a parser is likely to recognise, per section type.
_STANDARD_HEADINGS: dict[str, set[str]] = {
    "summary": {"summary", "professional summary", "profile", "professional profile", "career summary", "about me",
                "personal statement", "personal profile", "objective", "career objective"},
    "experience": {"experience", "work experience", "professional experience", "employment", "employment history",
                   "work history", "career history", "relevant experience"},
    "education": {"education", "education and training", "academic background", "qualifications", "academic qualifications"},
    "projects": {"projects", "selected projects", "key projects", "personal projects", "portfolio"},
    "skills": {"skills", "technical skills", "core skills", "key skills", "core competencies", "competencies",
               "skills and tools", "tools and technologies"},
    "certifications": {"certifications", "certificates", "licenses and certifications", "licences and certifications",
                       "professional certifications", "training"},
    "languages": {"languages", "language skills"},
    "awards": {"awards", "honors", "honours", "awards and honors", "awards and honours", "achievements"},
    "publications": {"publications", "research", "papers"},
    "volunteering": {"volunteering", "volunteer experience", "community involvement", "volunteer work"},
}
_REQUIRED = ("experience", "education", "skills")
_FIRST_PERSON = re.compile(r"\b(I|me|my|mine|myself|we|our)\b")
_RESPONSIBLE = re.compile(r"\b(responsible for|duties included|tasked with|worked on|helped with)\b", re.I)
_METRIC = re.compile(r"\d|%|\bpercent\b", re.I)
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_WORD = re.compile(r"[A-Za-z][A-Za-z'’-]*")

# A small, high-signal US ↔ UK spelling map. Keys are US spellings.
_US_UK = {
    "optimize": "optimise", "optimized": "optimised", "optimizing": "optimising", "optimization": "optimisation",
    "organize": "organise", "organized": "organised", "organization": "organisation", "organizational": "organisational",
    "analyze": "analyse", "analyzed": "analysed", "analyzing": "analysing", "prioritize": "prioritise",
    "prioritized": "prioritised", "standardize": "standardise", "standardized": "standardised", "utilize": "utilise",
    "utilized": "utilised", "modernize": "modernise", "modernized": "modernised", "minimize": "minimise",
    "minimized": "minimised", "maximize": "maximise", "maximized": "maximised", "specialize": "specialise",
    "specialized": "specialised", "recognized": "recognised", "customized": "customised", "visualization": "visualisation",
    "centralized": "centralised", "color": "colour", "behavior": "behaviour", "labor": "labour", "favor": "favour",
    "honor": "honour", "center": "centre", "centered": "centred", "program": "programme", "catalog": "catalogue",
    "license": "licence", "defense": "defence", "traveled": "travelled", "traveling": "travelling",
    "modeling": "modelling", "modeled": "modelled", "labeled": "labelled", "labeling": "labelling",
    "canceled": "cancelled", "enrollment": "enrolment", "fulfill": "fulfil", "judgment": "judgement",
}
_UK_US = {uk: us for us, uk in _US_UK.items()}
# Words that are valid in both variants in some senses ("program" in computing, "license" as a verb in UK).
_AMBIGUOUS = {"program", "license"}


def _check(key: str, group: str, status: str, title: str, message: str = "", *, section_id: str = "",
           item_id: str = "") -> dict:
    return {"key": key, "group": group, "status": status, "title": title, "message": message,
            "section_id": section_id, "item_id": item_id}


def _visible_sections(content: dict) -> list[dict]:
    return [s for s in content.get("sections", []) if s.get("visible", True)]


def _visible_items(sec: dict) -> list[dict]:
    return [i for i in sec.get("items", []) if i.get("visible", True)]


def _all_text(content: dict) -> str:
    h = content.get("header", {})
    parts = [h.get("full_name", ""), h.get("headline", "")]
    for s in _visible_sections(content):
        parts += [s.get("title", ""), s.get("text", "")]
        for i in _visible_items(s):
            parts += [i.get("title", ""), i.get("subtitle", ""), i.get("text", ""), *i.get("bullets", []),
                      *i.get("technologies", [])]
    return "\n".join(p for p in parts if p)


def _month(v: str, end: bool = False) -> int | None:
    if not v:
        return None
    y, _, m = v.partition("-")
    return int(y) * 12 + (int(m) - 1 if m else (11 if end else 0))


# ------------------------------------------------------------------ groups
def check_content(content: dict) -> list[dict]:
    out = []
    h = content.get("header", {})
    missing = [label for key, label in (("full_name", "name"), ("email", "email"), ("phone", "phone"))
               if not (h.get(key) or "").strip()]
    if missing:
        out.append(_check("contact", "content", "fail" if "name" in missing or "email" in missing else "warn",
                          "Contact details incomplete", f"Add your {', '.join(missing)} to the header.",
                          section_id="header"))
    else:
        out.append(_check("contact", "content", "pass", "Name, email and phone are present", section_id="header"))
    if h.get("email") and not _EMAIL.match(h["email"]):
        out.append(_check("email_format", "content", "fail", "Email address looks invalid", h["email"], section_id="header"))

    visible = _visible_sections(content)
    types = {s["type"] for s in visible}
    for t in _REQUIRED:
        if t not in types:
            out.append(_check(f"missing:{t}", "content", "warn", f"No visible {DEFAULT_TITLES[t]} section",
                              "Most recruiters and parsing tools expect this section."))
    for s in visible:
        if s["type"] == "summary":
            words = len(_WORD.findall(s.get("text", "")))
            if not words:
                out.append(_check(f"empty:{s['id']}", "content", "warn", "Summary is empty",
                                  "Write 2–4 lines, or hide the section.", section_id=s["id"]))
            elif words > 120:
                out.append(_check(f"long_summary:{s['id']}", "content", "warn", "Summary is long",
                                  f"{words} words — aim for under 80.", section_id=s["id"]))
            continue
        if s["type"] != "custom" and not _visible_items(s):
            out.append(_check(f"empty:{s['id']}", "content", "fail", f"“{s['title']}” is empty",
                              "Add entries or hide the section so it isn't exported blank.", section_id=s["id"]))
        if s["type"] == "experience":
            for i in _visible_items(s):
                n = len(i.get("bullets", []))
                label = " · ".join(x for x in (i.get("title"), i.get("subtitle")) if x) or "A role"
                if n == 0 and not i.get("text"):
                    out.append(_check(f"no_bullets:{i['id']}", "content", "warn", f"{label}: no achievements",
                                      "Add 2–5 bullets describing results.", section_id=s["id"], item_id=i["id"]))
                elif n > 8:
                    out.append(_check(f"many_bullets:{i['id']}", "content", "warn", f"{label}: {n} bullets",
                                      "Keep the 3–6 strongest; extra bullets dilute the best ones.",
                                      section_id=s["id"], item_id=i["id"]))
            bullets = [b for i in _visible_items(s) for b in i.get("bullets", [])]
            if len(bullets) >= 4:
                with_metric = sum(1 for b in bullets if _METRIC.search(b))
                if with_metric / len(bullets) < 0.25:
                    out.append(_check("metrics", "content", "info", "Few measurable results",
                                      f"{with_metric} of {len(bullets)} bullets include a number. Add scale, impact or "
                                      "frequency where you can verify it.", section_id=s["id"]))
    return out


def check_dates(content: dict) -> list[dict]:
    out = []
    precisions = set()
    current_count = 0
    for s in _visible_sections(content):
        if s["type"] not in ("experience", "education", "projects", "volunteering"):
            continue
        for i in _visible_items(s):
            label = i.get("title") or i.get("subtitle") or "An entry"
            start, end = i.get("start_date", ""), i.get("end_date", "")
            for v in (start, end):
                if v:
                    precisions.add("month" if "-" in v else "year")
            if s["type"] == "experience":
                if not start:
                    out.append(_check(f"no_start:{i['id']}", "dates", "warn", f"{label}: missing start date",
                                      section_id=s["id"], item_id=i["id"]))
                if not end and not i.get("is_current"):
                    out.append(_check(f"no_end:{i['id']}", "dates", "warn", f"{label}: missing end date",
                                      "Add an end date or mark it as your current role.", section_id=s["id"], item_id=i["id"]))
                current_count += bool(i.get("is_current"))
            a, b = _month(start), _month(end, end=True)
            if a is not None and b is not None and b < a and not i.get("is_current"):
                out.append(_check(f"order:{i['id']}", "dates", "fail", f"{label}: end date is before start date",
                                  section_id=s["id"], item_id=i["id"]))
    if precisions == {"month", "year"}:
        out.append(_check("mixed_precision", "dates", "info", "Mixed date precision",
                          "Some dates show a month and others only a year. Consistent dates read more cleanly."))
    if current_count > 2:
        out.append(_check("many_current", "dates", "info", f"{current_count} roles marked as current",
                          "Check that these roles really are ongoing."))
    if not out:
        out.append(_check("dates_ok", "dates", "pass", "Dates are complete and consistent"))
    return out


def check_headings(content: dict) -> list[dict]:
    out = []
    for s in _visible_sections(content):
        if s["type"] == "custom":
            continue
        title = re.sub(r"\s+", " ", s.get("title", "")).strip().lower().replace("&", "and")
        if title not in _STANDARD_HEADINGS.get(s["type"], set()):
            out.append(_check(f"heading:{s['id']}", "headings", "warn", f"Non-standard heading “{s['title']}”",
                              f"Parsing tools recognise standard headings more reliably, e.g. “{DEFAULT_TITLES[s['type']]}”.",
                              section_id=s["id"]))
    if not out:
        out.append(_check("headings_ok", "headings", "pass", "Section headings use standard wording"))
    return out


def check_layout(content: dict, template: dict) -> list[dict]:
    out = []
    level = template.get("ats_level", "strong")
    layout = template.get("style", {}).get("layout", "single")
    if level == "strong":
        out.append(_check("template", "layout", "pass", f"{template.get('name', 'Template')}: single-column, standard headings"))
    elif layout == "sidebar":
        out.append(_check("template", "layout", "warn", "Two-column template — potential parsing risk",
                          "Some applicant tracking systems read side panels out of order. Use an ATS-oriented template "
                          "for online application forms."))
    else:
        out.append(_check("template", "layout", "info", "Decorative template",
                          "Mostly machine-readable; decorative typography may reduce parsing reliability."))
    hidden = [s["title"] for s in content.get("sections", []) if not s.get("visible", True)]
    if hidden:
        out.append(_check("hidden", "layout", "info", f"{len(hidden)} hidden section(s)",
                          f"Not exported: {', '.join(hidden)}."))
    return out


def _norm_bullet(b: str) -> str:
    return " ".join(_WORD.findall(b.lower()))


def check_repetition(content: dict) -> list[dict]:
    out = []
    bullets: list[tuple[str, str, str]] = []  # (section_id, item_id, text)
    for s in _visible_sections(content):
        for i in _visible_items(s):
            bullets += [(s["id"], i["id"], b) for b in i.get("bullets", [])]
    seen: dict[str, tuple[str, str, str]] = {}
    for sid, iid, b in bullets:
        n = _norm_bullet(b)
        if len(n) < 12:
            continue
        words = set(n.split())
        dup = seen.get(n)
        if dup is None:
            for other, ref in seen.items():
                ow = set(other.split())
                if len(words & ow) / max(len(words | ow), 1) >= 0.8:
                    dup = ref
                    break
        if dup:
            out.append(_check(f"dup:{iid}:{len(out)}", "repetition", "warn", "Duplicate or near-duplicate bullet",
                              f"“{b[:90]}”", section_id=sid, item_id=iid))
        else:
            seen[n] = (sid, iid, b)
    verbs = Counter(w[0].lower() for _, _, b in bullets if (w := _WORD.findall(b)))
    for verb, n in verbs.most_common():
        if n <= 3:
            break
        out.append(_check(f"verb:{verb}", "repetition", "info", f"“{verb.capitalize()}” starts {n} bullets",
                          "Vary your opening verbs so each achievement stands out."))
    if not out:
        out.append(_check("repetition_ok", "repetition", "pass", "No repeated bullets or overused opening verbs"))
    return out


def check_readability(content: dict) -> list[dict]:
    out = []
    first_person = responsible = 0
    for s in _visible_sections(content):
        texts = [(s.get("text", ""), "", False)]
        for i in _visible_items(s):
            texts += [(i.get("text", ""), i["id"], False), *((b, i["id"], True) for b in i.get("bullets", []))]
        for t, iid, is_bullet in texts:
            if not t:
                continue
            words = len(_WORD.findall(t))
            if is_bullet and words > 35:
                out.append(_check(f"long:{iid}:{len(out)}", "readability", "warn", f"Long bullet ({words} words)",
                                  f"“{t[:80]}…” — aim for under 30 words.", section_id=s["id"], item_id=iid))
            if _FIRST_PERSON.search(t):
                first_person += 1
            if _RESPONSIBLE.search(t):
                responsible += 1
    if first_person:
        out.append(_check("first_person", "readability", "info", f"First-person pronouns in {first_person} place(s)",
                          "Resumes usually omit “I”, “my” and “we” — start with the action instead."))
    if responsible:
        out.append(_check("weak_phrasing", "readability", "warn", f"Duty-style phrasing in {responsible} place(s)",
                          "Replace “responsible for” or “worked on” with what you achieved."))
    if not out:
        out.append(_check("readability_ok", "readability", "pass", "Bullets are concise and action-led"))
    return out


def check_claims(content: dict, profile: dict | None) -> list[dict]:
    out = []
    skill_items = [i for s in _visible_sections(content) if s["type"] == "skills" for i in _visible_items(s)]
    if len(skill_items) > 30:
        out.append(_check("many_skills", "claims", "warn", f"{len(skill_items)} skills listed",
                          "Long lists dilute your strongest skills. Keep the ones relevant to the role."))
    if profile is not None:
        by_id = {s["id"]: s for s in profile.get("skills", [])}
        unsupported = []
        for i in skill_items:
            ps = by_id.get(i.get("source_id", ""))
            if ps is not None and not (ps["evidence_experience_ids"] or ps["evidence_project_ids"]):
                unsupported.append(i.get("title", ""))
        if unsupported:
            shown = ", ".join(unsupported[:8]) + ("…" if len(unsupported) > 8 else "")
            out.append(_check("unsupported_skills", "claims", "info", f"{len(unsupported)} skill(s) without linked evidence",
                              f"{shown}. Link them to an experience or project in your Career DNA, or be ready to "
                              "give an example in interview."))
    if not out:
        out.append(_check("claims_ok", "claims", "pass", "Skills are backed by experience or projects"))
    return out


def check_country(content: dict, pack: dict | None, template: dict) -> list[dict]:
    if pack is None:
        return [_check("no_country", "country", "info", "No target country set",
                       "Set a target country to check spelling, length and local conventions.")]
    out = []
    text = _all_text(content)
    words = Counter(w.lower() for w in _WORD.findall(text))
    wrong_map = _UK_US if pack["spelling"] == "en-US" else _US_UK
    wrong = sorted(w for w in words if w in wrong_map and w not in _AMBIGUOUS)
    variant = "US" if pack["spelling"] == "en-US" else "UK"
    if wrong:
        fixes = ", ".join(f"{w} → {wrong_map[w]}" for w in wrong[:6])
        out.append(_check("spelling", "country", "warn", f"Spelling doesn't match {variant} English", fixes))
    else:
        out.append(_check("spelling", "country", "pass", f"Spelling is consistent with {variant} English"))
    personal_rule = next((r for r in pack["rules"] if r["key"] == "personal_details"), None)
    if personal_rule and re.search(r"\b(date of birth|d\.o\.b|marital status|married|single|nationality|religion|"
                                   r"gender|age:\s*\d)\b", text, re.I):
        out.append(_check("personal", "country", "warn", "Personal details found", personal_rule["guidance"]))
    if template.get("style", {}).get("photo"):
        photo_rule = next((r for r in pack["rules"] if r["key"] == "photo"), None)
        if photo_rule and photo_rule["severity"] == "warn":
            out.append(_check("photo", "country", "warn", photo_rule["title"], photo_rule["guidance"]))
    out.append(_check("paper", "country", "info", f"{pack['name']}: {pack['doc_label']} on {pack['paper']} paper",
                      f"Typical length: {pack['length'].get('mid', '')} for mid-career. Exports use {pack['paper']} automatically."))
    return out


def check_keywords(content: dict, analysis: dict, result: dict) -> list[dict]:
    """Compare the job's keywords with this resume's text and with Career DNA evidence (QA-03/04)."""
    text = _all_text(content)
    dna = {k["term"]: k["status"] for k in result.get("keywords", [])}
    present, unsupported, available, missing = [], [], [], []
    for term in analysis.get("keywords", []):
        in_resume = bool(term_pattern(term).search(text))
        status = dna.get(term, "missing")
        if in_resume and status == "evidenced":
            present.append(term)
        elif in_resume:
            unsupported.append(term)
        elif status == "evidenced":
            available.append(term)
        else:
            missing.append(term)
    out = []
    if analysis.get("requirements"):
        # Coverage of this version itself (visible content only), on the same scale as the Job Match indicator.
        from app.modules.jobmatch.match import content_coverage

        cov = content_coverage(analysis, content)
        out.append(_check("job_coverage", "keywords", "pass" if cov >= 70 else "info" if cov >= 45 else "warn",
                          f"Job description coverage: this version shows {cov}% of the identified requirements",
                          (result.get("coverage") or {}).get("method", "")
                          + f" Your Career DNA as a whole covers {(result.get('coverage') or {}).get('score', 0)}%."))
    total = len(analysis.get("keywords", []))
    if not total:
        return [*out, _check("kw_none", "keywords", "info", "No recognisable skill keywords in this job description")]
    out.append(_check("kw_present", "keywords", "pass" if present else "info",
                      f"{len(present)} of {total} job keywords appear in this resume with evidence", ", ".join(present)))
    if available:
        out.append(_check("kw_available", "keywords", "warn", f"{len(available)} evidenced keyword(s) not in this resume",
                          f"{', '.join(available)} — your Career DNA supports these; consider surfacing them."))
    if unsupported:
        out.append(_check("kw_unsupported", "keywords", "info", f"{len(unsupported)} keyword(s) without linked evidence",
                          f"{', '.join(unsupported)} — mentioned, but not backed by an experience or project."))
    if missing:
        out.append(_check("kw_missing", "keywords", "info", f"{len(missing)} keyword(s) you haven't evidenced",
                          f"{', '.join(missing)} — only add these if they're genuinely true."))
    return out


def run_checks(content: dict, template: dict, *, pack: dict | None = None, profile: dict | None = None,
               job: tuple[dict, dict] | None = None) -> dict:
    checks = [
        *check_content(content), *check_dates(content), *check_headings(content), *check_layout(content, template),
        *check_repetition(content), *check_readability(content), *check_claims(content, profile),
        *check_country(content, pack, template),
    ]
    if job is not None:
        checks += check_keywords(content, *job)
    counts = Counter(c["status"] for c in checks)
    return {
        "checks": checks,
        "counts": {s: counts.get(s, 0) for s in ("fail", "warn", "info", "pass")},
        "groups": [{"key": g, "label": GROUP_LABELS[g]} for g in GROUPS if any(c["group"] == g for c in checks)],
        "note": "Quality checks are guidance based on common recruiter and parsing practice. "
                "They don't predict how any specific employer or ATS will rank your resume.",
    }
