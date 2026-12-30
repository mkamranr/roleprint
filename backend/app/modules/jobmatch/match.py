"""Evidence-based matching of job requirements against Career DNA (JOB-03/04/05) and tailoring suggestions.

Every supported or partial match cites the profile item it came from. Anything without evidence is
reported as a gap. The coverage indicator is a transparent weighted ratio, not a hiring prediction.
"""
from __future__ import annotations

import copy
import re
from datetime import date

from app.modules.jobmatch.analyze import significant_words
from app.modules.jobmatch.lexicon import term_pattern

WEIGHTS = {"required": 2, "preferred": 1}
# Marks achievement bullets the user wrote while answering "Do you have this experience?".
ANSWER_NOTE = "Added from a job-match answer"
CREDIT = {"supported": 1.0, "partial": 0.5, "gap": 0.0}
_DEGREE_RANK = {"bachelor": 1, "master": 2, "phd": 3}
_DEGREE_PATTERNS = [
    ("phd", re.compile(r"\b(ph\.?\s?d|doctor|dphil)", re.I)),
    ("master", re.compile(r"\b(master|msc|m\.sc|mba|m\.?eng|m\.?a\b|m\.?s\b|mphil|llm|mdes|mfa)", re.I)),
    ("bachelor", re.compile(r"\b(bachelor|bsc|b\.sc|b\.?eng|b\.?a\b|b\.?s\b|btech|b\.?tech|bcom|bba|llb|bdes|bfa|degree)", re.I)),
]


# ------------------------------------------------------------------ profile index
def _month_index(v: str, end: bool = False) -> int | None:
    if not v:
        return None
    y, _, m = v.partition("-")
    return int(y) * 12 + (int(m) - 1 if m else (11 if end else 0))


def total_experience_years(experiences: list[dict]) -> float:
    today = date.today()
    now = today.year * 12 + today.month - 1
    spans: list[tuple[int, int]] = []
    for e in experiences:
        s = _month_index(e.get("start_date", ""))
        en = now if e.get("is_current") else _month_index(e.get("end_date", ""), end=True)
        if s is not None and en is not None and en >= s:
            spans.append((s, en + 1))
    spans.sort()
    total, cur_s, cur_e = 0, None, None
    for s, e in spans:
        if cur_e is None or s > cur_e:
            if cur_e is not None:
                total += cur_e - cur_s
            cur_s, cur_e = s, e
        else:
            cur_e = max(cur_e, e)
    if cur_e is not None:
        total += cur_e - cur_s
    return round(total / 12, 1)


def highest_degree(education: list[dict]) -> str | None:
    best = None
    for e in education:
        text = f"{e.get('qualification', '')} {e.get('field_of_study', '')}"
        for lvl, pat in _DEGREE_PATTERNS:
            if pat.search(text):
                if best is None or _DEGREE_RANK[lvl] > _DEGREE_RANK[best]:
                    best = lvl
                break
    return best


def _sources(profile: dict) -> list[dict]:
    """Flatten profile evidence into searchable units, each with a reference back to its item."""
    units: list[dict] = []
    for e in profile["experiences"]:
        label = f"{e['title']} · {e['employer']}"
        units.append({"kind": "experience", "id": e["id"], "label": label, "strength": "evidence",
                      "text": f"{e['title']} {e['description']} {' '.join(e['technologies'])}"})
        for b in e["bullets"]:
            units.append({"kind": "experience", "id": e["id"], "label": label, "strength": "evidence",
                          "text": b["text"], "bullet": b["text"]})
    for p in profile["projects"]:
        units.append({"kind": "project", "id": p["id"], "label": p["name"], "strength": "evidence",
                      "text": f"{p['name']} {p['role']} {p['description']} {' '.join(p['technologies'])}"})
    for c in profile["certifications"]:
        units.append({"kind": "certification", "id": c["id"], "label": c["name"], "strength": "evidence",
                      "text": f"{c['name']} {c['issuer']}"})
    for ed in profile["education"]:
        units.append({"kind": "education", "id": ed["id"], "label": ed["qualification"] or ed["institution"],
                      "strength": "evidence", "text": f"{ed['qualification']} {ed['field_of_study']} {ed['details']}"})
    for lang in profile.get("languages", []):
        # A spoken language in the Languages section is the evidence a job ad asks for.
        units.append({"kind": "language", "id": lang["id"], "label": lang["name"], "strength": "evidence",
                      "text": f"{lang['name']} {lang.get('proficiency', '')}"})
    for s in profile["skills"]:
        linked = bool(s.get("evidence_experience_ids") or s.get("evidence_project_ids"))
        units.append({"kind": "skill", "id": s["id"], "label": s["name"],
                      "strength": "evidence" if linked else "claim", "text": s["name"]})
    p = profile["profile"]
    units.append({"kind": "summary", "id": "", "label": "Professional summary", "strength": "claim",
                  "text": f"{p['headline']} {p['summary']}"})
    return units


def _snippet(text: str, m: re.Match) -> str:
    s, e = max(0, m.start() - 50), min(len(text), m.end() + 70)
    return ("…" if s else "") + text[s:e].strip() + ("…" if e < len(text) else "")


def user_aliases(profile: dict) -> dict[str, tuple[str, ...]]:
    """Skill name -> the "also known as" names the user gave it."""
    out: dict[str, tuple[str, ...]] = {}
    for s in profile.get("skills", []):
        names = tuple(a.strip() for a in (s.get("aliases") or "").split(",") if len(a.strip()) >= 2)
        if names:
            out[s["name"]] = names
    return out


def _term_evidence(term: str, units: list[dict],
                   aliases: dict[str, tuple[str, ...]] | None = None) -> tuple[str, list[dict]]:
    pat = term_pattern(term, (aliases or {}).get(term, ()))
    evidence: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for u in units:
        m = pat.search(u["text"])
        if not m:
            continue
        key = (u["kind"], u["id"])
        if key in seen:
            continue
        seen.add(key)
        evidence.append({"kind": u["kind"], "id": u["id"], "label": u["label"], "strength": u["strength"],
                         "snippet": _snippet(u["text"], m)})
    if any(e["strength"] == "evidence" for e in evidence):
        status = "supported"
    elif evidence:
        status = "partial"
    else:
        status = "gap"
    evidence.sort(key=lambda e: e["strength"] != "evidence")
    return status, evidence[:5]


# ------------------------------------------------------------------ matching
def match_profile(analysis: dict, profile: dict) -> dict:
    units = _sources(profile)
    years_have = total_experience_years(profile["experiences"])
    degree_have = highest_degree(profile["education"])
    term_cache: dict[str, tuple[str, list[dict]]] = {}
    aliases = user_aliases(profile)
    results: list[dict] = []

    for req in analysis["requirements"]:
        explanation = ""
        evidence: list[dict] = []
        term_status: dict[str, str] = {}
        if req["kind"] == "skill":
            for t in req["terms"]:
                if t not in term_cache:
                    term_cache[t] = _term_evidence(t, units, aliases)
                st, ev = term_cache[t]
                term_status[t] = st
                evidence.extend(ev)
            statuses = list(term_status.values())
            if all(s == "supported" for s in statuses):
                status = "supported"
            elif any(s != "gap" for s in statuses):
                status = "partial"
            else:
                status = "gap"
            missing = [t for t, s in term_status.items() if s == "gap"]
            claimed = [t for t, s in term_status.items() if s == "partial"]
            parts = []
            if missing:
                parts.append(f"No evidence found for {', '.join(missing)}.")
            if claimed:
                parts.append(f"{', '.join(claimed)} listed as a skill or in your summary but not linked to a role or project.")
            explanation = " ".join(parts) or "Backed by your experience or projects."
        elif req["kind"] == "years":
            need = req["years"] or 0
            status = "supported" if years_have >= need else "partial" if years_have >= max(need - 1, 0.5) else "gap"
            explanation = f"Requires about {need} years; your dated experience totals {years_have} years in total."
            evidence = [{"kind": "experience", "id": e["id"], "label": f"{e['title']} · {e['employer']}",
                         "strength": "evidence", "snippet": f"{e['start_date']} – {'present' if e['is_current'] else e['end_date']}"}
                        for e in profile["experiences"][:3] if e["start_date"]]
            if req["terms"]:
                # "5+ years of Python": total years alone isn't proof of years in that specific skill.
                for t in req["terms"]:
                    if t not in term_cache:
                        term_cache[t] = _term_evidence(t, units, aliases)
                    term_status[t] = term_cache[t][0]
                    evidence = term_cache[t][1][:3] + evidence
                if any(s == "gap" for s in term_status.values()):
                    status = "gap" if all(s == "gap" for s in term_status.values()) else "partial"
                elif status == "supported" and any(s == "partial" for s in term_status.values()):
                    status = "partial"
                explanation += (f" Skill evidence: {', '.join(f'{t} ({s})' for t, s in term_status.items())}."
                                " Check that your years in this specific area meet the requirement.")
        elif req["kind"] == "degree":
            need = req["degree"]
            if degree_have and _DEGREE_RANK[degree_have] >= _DEGREE_RANK.get(need, 1):
                status = "supported"
            elif degree_have or profile["education"]:
                status = "partial"
            else:
                status = "gap"
            explanation = f"Asks for a {need} degree; highest found in your education: {degree_have or 'none recorded'}."
            evidence = [{"kind": "education", "id": ed["id"], "label": ed["qualification"] or ed["institution"],
                         "strength": "evidence", "snippet": f"{ed['qualification']} {ed['field_of_study']}".strip()}
                        for ed in profile["education"][:2]]
        else:
            # General requirement: only word overlap is possible, so the best we claim is "partial".
            words = significant_words(req["text"])
            best, best_score = None, 0.0
            for u in units:
                if u["strength"] != "evidence" or not words:
                    continue
                score = len(words & significant_words(u["text"])) / len(words)
                if score > best_score:
                    best, best_score = u, score
            if best and best_score >= 0.34:
                status = "partial"
                evidence = [{"kind": best["kind"], "id": best["id"], "label": best["label"], "strength": "evidence",
                             "snippet": best["text"][:160]}]
                explanation = "Related wording found — check it really demonstrates this requirement."
            else:
                status = "gap"
                explanation = "Couldn't find related evidence. If you have it, add it to your Career DNA."
        results.append({**req, "status": status, "evidence": evidence[:5], "term_status": term_status,
                        "explanation": explanation})

    # coverage indicator
    components = []
    earned = possible = 0.0
    for r in results:
        w = WEIGHTS[r["priority"]]
        c = CREDIT[r["status"]]
        earned += w * c
        possible += w
        components.append({"id": r["id"], "priority": r["priority"], "status": r["status"], "weight": w, "credit": c})
    coverage = round(100 * earned / possible) if possible else 0

    # keyword report
    keywords = []
    for t in analysis["keywords"]:
        if t not in term_cache:
            term_cache[t] = _term_evidence(t, units, aliases)
        st, ev = term_cache[t]
        keywords.append({"term": t, "status": {"supported": "evidenced", "partial": "claimed", "gap": "missing"}[st],
                         "sources": [e["label"] for e in ev[:3]]})

    return {
        "coverage": {
            "score": coverage, "earned": earned, "possible": possible,
            "method": "Each requirement is weighted (required = 2, preferred = 1) and credited "
                      "(supported = 1, partial = 0.5, gap = 0). Score = earned ÷ possible.",
            "components": components,
            "label": "Content coverage indicator — not a prediction of hiring outcomes.",
        },
        "requirements": results,
        "counts": {s: sum(1 for r in results if r["status"] == s) for s in ("supported", "partial", "gap")},
        "keywords": keywords,
        "recommended_achievements": recommend_achievements(analysis, profile),
        "profile_facts": {"years_experience": years_have, "highest_degree": degree_have},
    }


def recommend_achievements(analysis: dict, profile: dict, limit: int = 6) -> list[dict]:
    jd_terms = {t.lower() for r in analysis["requirements"] for t in r["terms"]} | {k.lower() for k in analysis["keywords"]}
    jd_words = set().union(*(significant_words(t) for t in [*analysis["responsibilities"],
                                                             *(r["text"] for r in analysis["requirements"])])) \
        if (analysis["responsibilities"] or analysis["requirements"]) else set()
    scored = []
    for e in profile["experiences"]:
        for b in e["bullets"]:
            matched = sorted(t for t in jd_terms if term_pattern(_canonical(t, analysis)).search(b["text"]))
            overlap = len(significant_words(b["text"]) & jd_words)
            score = 3 * len(matched) + overlap + (1 if b.get("metric") else 0)
            if score >= 2:
                scored.append({"experience_id": e["id"], "role": f"{e['title']} · {e['employer']}",
                               "text": b["text"], "matched_terms": [_canonical(t, analysis) for t in matched],
                               "score": score})
    scored.sort(key=lambda x: -x["score"])
    return scored[:limit]


def _canonical(lower_term: str, analysis: dict) -> str:
    for t in analysis["keywords"]:
        if t.lower() == lower_term:
            return t
    for r in analysis["requirements"]:
        for t in r["terms"]:
            if t.lower() == lower_term:
                return t
    return lower_term


# ------------------------------------------------------------------ tailoring suggestions
def build_suggestions(analysis: dict, result: dict, profile: dict, country_order: list[str] | None) -> list[dict]:
    out: list[dict] = []
    supported_terms = {t for r in result["requirements"] for t, s in r["term_status"].items() if s == "supported"}
    matched_terms = {t.lower() for r in result["requirements"] for t, s in r["term_status"].items() if s != "gap"}
    skill_names = {s["name"].lower() for s in profile["skills"]}

    matched_skills = [s["name"] for s in profile["skills"] if s["name"].lower() in matched_terms]
    if matched_skills:
        out.append({"id": "skills_order", "kind": "reorder_skills", "title": "Put matching skills first",
                    "detail": f"Move {', '.join(matched_skills[:6])} to the top of your skills list.",
                    "why": "Recruiters scan the first items; these match the job's requirements.", "payload": {"names": matched_skills}})

    # Lines written while answering the job's questions stay last in their role (see apply_suggestions).
    answered = {b["text"] for e in profile["experiences"] for b in e["bullets"] if b.get("evidence_note") == ANSWER_NOTE}
    by_exp: dict[str, list[str]] = {}
    for a in result["recommended_achievements"]:
        if a["text"] not in answered:
            by_exp.setdefault(a["experience_id"], []).append(a["text"])
    for e in profile["experiences"]:
        bullets = by_exp.get(e["id"])
        if bullets and e["bullets"] and e["bullets"][0]["text"] != bullets[0]:
            out.append({"id": f"bullets:{e['id']}", "kind": "reorder_bullets",
                        "title": f"Lead with relevant achievements at {e['employer'] or e['title']}",
                        "detail": f"Move “{bullets[0][:90]}” to the top of this role.",
                        "why": "It mentions skills or responsibilities from the job description.",
                        "payload": {"experience_id": e["id"], "bullets": bullets}})

    for t in sorted(supported_terms):
        if t.lower() not in skill_names:
            out.append({"id": f"add_skill:{t}", "kind": "add_skill", "title": f"Add “{t}” to skills",
                        "detail": f"{t} appears in your experience or projects but not in your skills list.",
                        "why": "It's a requirement you can evidence, so listing it is accurate.", "payload": {"name": t}})

    if len(profile["projects"]) >= 3:
        relevant = {ev["id"] for r in result["requirements"] for ev in r["evidence"] if ev["kind"] == "project"}
        for p in profile["projects"]:
            if p["id"] not in relevant:
                out.append({"id": f"hide_project:{p['id']}", "kind": "hide_item", "title": f"Hide project “{p['name']}”",
                            "detail": "It doesn't relate to any requirement in this job.",
                            "why": "Shorter, focused resumes are easier to scan. It stays in your Career DNA.",
                            "payload": {"section": "projects", "source_id": p["id"]}})

    if country_order:
        out.append({"id": "country_order", "kind": "section_order", "title": "Use the recommended section order for this country",
                    "detail": " → ".join(s.title() for s in country_order[:5]) + " …",
                    "why": "Matches common expectations in the target country (Country Lens).", "payload": {"order": country_order}})
    return out


def line_key(text: str) -> str:
    return text.strip().rstrip(".!? ").lower()


def apply_suggestions(content: dict, suggestions: list[dict], accepted: set[str],
                      keep_last: set[str] | frozenset[str] = frozenset()) -> tuple[dict, list[str]]:
    """Apply accepted suggestions to a resume content copy. Returns (content, applied ids).

    ``keep_last`` holds line_key()s of achievements added from job-match answers: when bullets are reordered by
    relevance they stay at the end of their role (the line written for a requirement would otherwise lead).
    """
    c = copy.deepcopy(content)
    sections = {s["type"]: s for s in c["sections"]}
    applied: list[str] = []
    for s in suggestions:
        if s["id"] not in accepted:
            continue
        kind, pl = s["kind"], s["payload"]
        if kind == "reorder_skills" and "skills" in sections:
            order = {n.lower(): i for i, n in enumerate(pl["names"])}
            sections["skills"]["items"].sort(key=lambda it: order.get(it["title"].lower(), len(order)))
        elif kind == "reorder_bullets" and "experience" in sections:
            for it in sections["experience"]["items"]:
                if it.get("source_id") == pl["experience_id"]:
                    first = [b for b in pl["bullets"] if b in it["bullets"]]
                    ordered = first + [b for b in it["bullets"] if b not in first]
                    it["bullets"] = [b for b in ordered if line_key(b) not in keep_last] + \
                        [b for b in ordered if line_key(b) in keep_last]
        elif kind == "add_skill" and "skills" in sections:
            items = sections["skills"]["items"]
            if not any(i["title"].lower() == pl["name"].lower() for i in items):
                items.append({"id": f"tailor-{len(items)}", "source_id": "", "title": pl["name"], "subtitle": "",
                              "location": "", "start_date": "", "end_date": "", "is_current": False, "text": "",
                              "bullets": [], "technologies": [], "url": "", "visible": True})
        elif kind == "hide_item" and pl["section"] in sections:
            for it in sections[pl["section"]]["items"]:
                if it.get("source_id") == pl["source_id"]:
                    it["visible"] = False
        elif kind == "section_order":
            rank = {t: i for i, t in enumerate(pl["order"])}
            c["sections"].sort(key=lambda sec: rank.get(sec["type"], len(rank)))
        else:
            continue
        applied.append(s["id"])
    return c, applied


# ------------------------------------------------------------------ coverage of one resume version
def content_profile(content: dict) -> dict:
    """Read a resume's visible content as a Career DNA-shaped profile, so it can be scored by match_profile()."""
    prof: dict = {"profile": {"headline": (content.get("header") or {}).get("headline", ""), "summary": ""},
                  "experiences": [], "projects": [], "certifications": [], "education": [], "skills": [],
                  "languages": []}
    n = 0
    for sec in content.get("sections", []):
        if not sec.get("visible", True):
            continue
        kind = sec.get("type")
        if kind == "summary":
            prof["profile"]["summary"] = sec.get("text", "")
            continue
        for it in sec.get("items", []):
            if not it.get("visible", True):
                continue
            n += 1
            iid = f"c{n}"
            title, sub, text = it.get("title", ""), it.get("subtitle", ""), it.get("text", "")
            bullets = [b for b in it.get("bullets", []) if b]
            techs = list(it.get("technologies", []))
            if kind == "experience":
                prof["experiences"].append({
                    "id": iid, "title": title, "employer": sub, "description": text, "technologies": techs,
                    "bullets": [{"text": b, "metric": ""} for b in bullets], "start_date": it.get("start_date", ""),
                    "end_date": it.get("end_date", ""), "is_current": it.get("is_current", False)})
            elif kind == "skills":
                prof["skills"].append({"id": iid, "name": title, "aliases": "",
                                       "evidence_experience_ids": [], "evidence_project_ids": []})
            elif kind == "education":
                prof["education"].append({"id": iid, "qualification": title, "institution": sub,
                                          "field_of_study": "", "details": "\n".join([text, *bullets])})
            elif kind == "certifications":
                prof["certifications"].append({"id": iid, "name": title, "issuer": sub})
            elif kind == "languages":
                prof["languages"].append({"id": iid, "name": title, "proficiency": sub})
            else:  # projects, volunteering, awards, publications, custom: evidence written in the resume
                prof["projects"].append({"id": iid, "name": title, "role": sub, "technologies": techs,
                                         "description": "\n".join([text, *bullets])})
    return prof


def content_coverage(analysis: dict, content: dict) -> int:
    """How much of a job's requirements one resume version shows (visible content only), on the same scale as the
    Career DNA coverage indicator."""
    return match_profile(analysis, content_profile(content))["coverage"]["score"]
