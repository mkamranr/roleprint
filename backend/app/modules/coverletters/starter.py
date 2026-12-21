"""Rule-based starter cover letter built only from confirmed Career DNA facts.

Nothing is invented: every factual sentence quotes or lightly rephrases a profile entry, and each one is
recorded in ``sources``. Things only the user can know (why this company) are left as clearly marked
``[bracketed]`` placeholders, and export refuses to run while placeholders remain.
"""
from __future__ import annotations

import math
import re
from datetime import date

from app.modules.jobmatch.match import recommend_achievements, total_experience_years

PLACEHOLDER_RE = re.compile(r"\[[^\]\n]{3,}\]")
_US_STYLE = {"US", "CA"}


def format_date(d: date, country: str) -> str:
    return f"{d:%B} {d.day}, {d.year}" if country.upper() in _US_STYLE else f"{d.day} {d:%B} {d.year}"


def closing_for(country: str) -> str:
    return "Sincerely," if country.upper() in _US_STYLE else "Kind regards,"


def _lcfirst(text: str) -> str:
    """'Designed X' -> 'designed X', but keep acronyms and proper nouns such as 'AWS' or 'Python'."""
    text = text.strip().rstrip(".;")
    first = text.split(" ", 1)[0]
    if len(first) > 1 and first[1:].islower():
        return text[0].lower() + text[1:]
    return text


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def _evidence_bullets(profile: dict, analysis: dict | None) -> list[dict]:
    if analysis:
        picked = recommend_achievements(analysis, profile, limit=3)
        if picked:
            return picked
    # Without a job: most recent roles first, prefer bullets with a measurable result.
    out = []
    for e in profile["experiences"][:3]:
        bullets = sorted(e["bullets"], key=lambda b: (not (b.get("metric") or re.search(r"\d", b["text"]))))
        if bullets:
            out.append({"experience_id": e["id"], "role": f"{e['title']} · {e['employer']}", "text": bullets[0]["text"]})
    return out[:3]


def build_starter(profile: dict, *, role: str, company: str, country: str,
                  analysis: dict | None = None, result: dict | None = None, today: date | None = None) -> tuple[dict, list[dict]]:
    p = profile["profile"]
    sources: list[dict] = []
    role_txt = role or "[Job title]"
    company_txt = company or "[Company]"

    # 1. Opening — role, plus headline and dated experience when known.
    opening = f"I am writing to apply for the {role_txt} position at {company_txt}."
    years = total_experience_years(profile["experiences"])
    if p.get("headline") and years >= 1:
        opening += f" I am a {p['headline']} with over {math.floor(years)} years of professional experience."
        sources.append({"kind": "profile", "id": "", "label": "Headline and dated experience",
                        "text": f"{p['headline']} · {math.floor(years)} years from your experience dates"})
    elif p.get("headline"):
        opening += f" I am a {p['headline']}."
        sources.append({"kind": "profile", "id": "", "label": "Headline", "text": p["headline"]})

    # 2. Evidence — achievements quoted from Career DNA, grouped by role.
    by_role: dict[str, list[dict]] = {}
    for b in _evidence_bullets(profile, analysis):
        by_role.setdefault(b["experience_id"], []).append(b)
    exp_by_id = {e["id"]: e for e in profile["experiences"]}
    position = {e["id"]: i for i, e in enumerate(profile["experiences"])}  # Career DNA order: most recent first
    evidence_sentences = []
    for exp_id, bullets in sorted(by_role.items(), key=lambda kv: position.get(kv[0], 99)):
        e = exp_by_id.get(exp_id)
        if not e:
            continue
        verb = "In my current role as" if e.get("is_current") else "As"
        first, *rest = bullets
        s = f"{verb} {e['title']} at {e['employer']}, I {_lcfirst(first['text'])}."
        for b in rest:
            s += f" I also {_lcfirst(b['text'])}."
        evidence_sentences.append(s)
        for b in bullets:
            sources.append({"kind": "experience", "id": exp_id, "label": f"{e['title']} · {e['employer']}", "text": b["text"]})
    evidence = " ".join(evidence_sentences)

    # 3. Skills — only requirements the match marked as supported, or skills with linked evidence.
    skills_par = ""
    if result:
        supported = []
        for r in result.get("requirements", []):
            for t, st in (r.get("term_status") or {}).items():
                if st == "supported" and t not in supported:
                    supported.append(t)
            if r["status"] == "supported" and r["kind"] == "skill":
                supported += [t for t in r["terms"] if t not in supported]
        if supported:
            skills_par = (f"Your requirements for {_join(supported[:5])} match work I have done in practice, "
                          "as detailed in my resume.")
            sources.append({"kind": "job_match", "id": "", "label": "Supported requirements", "text": ", ".join(supported[:5])})
    if not skills_par:
        evidenced = [s["name"] for s in profile["skills"] if s["evidence_experience_ids"] or s["evidence_project_ids"]][:5]
        if evidenced:
            skills_par = f"My core skills include {_join(evidenced)}, each backed by the experience described in my resume."
            sources.append({"kind": "skill", "id": "", "label": "Skills with linked evidence", "text": ", ".join(evidenced)})

    motivation = (f"[Add one or two sentences on why you want to join {company or 'this company'} specifically — "
                  "something genuine about their work, product or mission.]")
    closing_par = (f"I would welcome the opportunity to discuss how my experience could support "
                   f"{company or 'your team'}. Thank you for your time and consideration.")

    paragraphs = [x for x in (opening, " ".join(x for x in (evidence, skills_par) if x), motivation, closing_par) if x]
    content = {
        "sender": {"full_name": p.get("full_name", ""), "email": p.get("email", ""), "phone": p.get("phone", ""),
                   "location": p.get("location", "")},
        "date": format_date(today or date.today(), country),
        "recipient": {"name": "", "title": "", "company": company, "location": ""},
        "greeting": "Dear Hiring Manager,",
        "paragraphs": paragraphs,
        "closing": closing_for(country),
        "signature": p.get("full_name", ""),
    }
    return content, sources


def blank_letter(profile: dict, *, company: str, country: str, today: date | None = None) -> dict:
    content, _ = build_starter(profile, role="", company=company, country=country, today=today)
    content["paragraphs"] = []
    return content


def placeholders(content: dict) -> list[str]:
    text = "\n".join([*content.get("paragraphs", []), content.get("greeting", ""), content.get("closing", "")])
    return PLACEHOLDER_RE.findall(text)
