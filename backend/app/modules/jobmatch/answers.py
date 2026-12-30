""""Do you have this experience?" — yes/no questions about the job's skill requirements that Career DNA does not
show yet (gaps and partial matches), plus optional "make it stronger" questions for skills that are only in the
Skills list.

A "yes" becomes real evidence: the skill, the role or project where it was used (added to its tools and linked
as skill evidence) and, optionally, a line in the user's own words as an achievement there. Answers go either to
Career DNA or, for one tailored resume only, into an in-memory overlay that is never written to the profile.
Nothing is ever added without the user's answer.
"""
from __future__ import annotations

import copy
import hashlib
import re
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.jobmatch.lexicon import build_matcher, find_terms, term_kind, term_pattern
from app.modules.jobmatch.match import ANSWER_NOTE, user_aliases
from app.modules.profiles import models as pm

MAX_QUESTIONS = 15
MAX_DETAIL = 300
MAX_LEVEL = 40
_CTRL = re.compile(r"[\x00-\x1f\x7f]")
_WHERE = re.compile(r"^(exp|proj):[0-9a-f-]{36}$|^(skills|languages)$")
_PRIORITY_RANK = {"required": 0, "preferred": 1}


def clean(text: str) -> str:
    """One line of plain text: control characters removed, whitespace collapsed."""
    return re.sub(r"\s+", " ", _CTRL.sub(" ", text or "")).strip()


def question_key(term: str) -> str:
    return hashlib.sha1(term.lower().encode()).hexdigest()[:10]


def styled(text: str, siblings: list[str] | None = None) -> str:
    """The user's (or an accepted AI draft's) words as a resume line in the style of the lines already there:
    capital first letter, and a full stop only if most existing lines end with one (always, when there are none)."""
    s = text.rstrip()
    s = s[:1].upper() + s[1:]
    others = [b.rstrip() for b in (siblings or []) if b and b.strip()]
    stops = sum(1 for b in others if re.search(r"[.!?]$", b))
    if others and stops * 2 < len(others):
        return s.rstrip(".")  # this role's bullets don't end with a full stop
    return s if re.search(r"[.!?]$", s) else s + "."


def _lines(text: str) -> list[str]:
    return [ln.strip(" •-–*\t") for ln in (text or "").split("\n") if ln.strip(" •-–*\t")]


# ---------------------------------------------------------------- questions
def places(profile: dict) -> list[dict]:
    """Roles and projects the user can say they used a skill in."""
    out = [{"value": f"exp:{e['id']}", "label": f"{e['title']} — {e['employer']}"} for e in profile["experiences"]]
    out += [{"value": f"proj:{p['id']}", "label": f"Project: {p['name']}"} for p in profile["projects"]]
    out.append({"value": "skills", "label": "Add to my skills list only"})
    return out


def _question_text(term: str, kind: str, strengthen: bool) -> str:
    if kind == "language":
        return f"Do you speak {term} at a working level?"
    if strengthen:
        return f"{term} is in your Skills list. Did you use it in one of your roles or projects?"
    if kind == "soft":
        return f"Can you point to a role or project where you showed {term.lower()}?"
    return f"Have you worked with {term}?"


def questions(result: dict, profile: dict, state: dict | None = None) -> list[dict]:
    """Questions for the job's skill terms that Career DNA does not evidence yet.

    Gaps and partial matches come first (required before preferred, gaps before partial); skills that are only in
    the Skills list (claimed but not shown in a role or project) are separate, optional "make it stronger" questions.
    """
    previous = (state or {}).get("answers", {})
    aliases = user_aliases(profile)
    skill_names = [s["name"] for s in profile["skills"]]
    terms: dict[str, dict] = {}
    for req in result.get("requirements", []):
        for term, status in (req.get("term_status") or {}).items():
            if status == "supported":
                continue
            info = terms.setdefault(term, {"importance": req["priority"], "status": status, "context": req["text"]})
            if req["priority"] == "required":
                info["importance"] = "required"
            if status == "gap":
                info["status"] = "gap"
    out = []
    for term, info in terms.items():
        kind = term_kind(term)
        pat = term_pattern(term, aliases.get(term, ()))
        strengthen = info["status"] == "partial" and kind != "language" and any(pat.search(n) for n in skill_names)
        out.append({
            "key": question_key(term), "requirement": term, "kind": kind, "strengthen": strengthen,
            "status": info["status"], "importance": info["importance"],
            "question": _question_text(term, kind, strengthen), "context": info["context"][:300],
            "previous": None if strengthen else previous.get(term.lower()),
        })
    out.sort(key=lambda q: (_PRIORITY_RANK.get(q["importance"], 1), q["status"] != "gap"))
    gaps = [q for q in out if not q["strengthen"]][:MAX_QUESTIONS]
    listed = [q for q in out if q["strengthen"]][:MAX_QUESTIONS]
    return gaps + listed


def custom_question(data: dict | None) -> tuple[dict, dict] | None:
    """A skill or tool the user typed themselves ("Add something else"), as (question, yes-answer), or None."""
    if not data:
        return None
    name = clean(str(data.get("skill") or "").replace("<", " ").replace(">", " "))[:80]
    if len(name) < 2:
        return None
    known = find_terms(name, build_matcher())
    if known and known[0].lower() == name.lower():
        name = known[0]  # the vocabulary's spelling, e.g. "fastapi" -> "FastAPI"
    q = {"key": "custom", "requirement": name, "kind": term_kind(name), "strengthen": False}
    return q, {"answer": "yes", "where": str(data.get("where") or "skills"), "detail": str(data.get("detail") or "")}


# ---------------------------------------------------------------- answers for one tailored resume only
def collect(answers: dict, qs: list[dict], place_values: set[str]) -> dict:
    """Answers meant for one tailored resume only. Nothing is written to Career DNA."""
    by_key = {q["key"]: q for q in qs}
    out: dict = {"yes": {}, "no": []}
    for key, a in answers.items():
        q = by_key.get(key)
        answer = (a or {}).get("answer", "")
        if not q or answer not in ("yes", "no"):
            continue
        if answer == "no":
            out["no"].append(q["requirement"])
            continue
        where = str(a.get("where") or "skills")
        kind = q["kind"]
        out["yes"][q["requirement"].lower()] = {
            "requirement": q["requirement"], "kind": kind,
            "where": "languages" if kind == "language" else where if where in place_values else "skills",
            "detail": clean(str(a.get("detail") or ""))[:MAX_LEVEL if kind == "language" else MAX_DETAIL],
        }
    return out


def sanitize_list(items: object) -> list[dict]:
    """Clean a stored list of resume-only answers (kept on a resume so a refresh can re-apply them)."""
    out = []
    for a in (items if isinstance(items, list) else [])[:60]:
        if not isinstance(a, dict):
            continue
        name = clean(str(a.get("requirement") or "").replace("<", " ").replace(">", " "))[:80]
        if not name:
            continue
        kind = a.get("kind") if a.get("kind") in ("skill", "soft", "language") else "skill"
        where = str(a.get("where") or "skills")
        out.append({"requirement": name, "kind": kind, "where": where if _WHERE.match(where) else "skills",
                     "detail": clean(str(a.get("detail") or ""))[:MAX_DETAIL]})
    return out


def overlay(profile: dict, resume_answers: list[dict] | dict) -> dict:
    """Career DNA as one tailored resume should see it: the profile plus the resume-only answers (skill, tool and
    evidence on the chosen role or project, the user's line as an achievement there). In memory only."""
    items = list(resume_answers.values()) if isinstance(resume_answers, dict) else list(resume_answers or [])
    if not items:
        return profile
    p = copy.deepcopy(profile)
    exps = {e["id"]: e for e in p["experiences"]}
    projs = {x["id"]: x for x in p["projects"]}
    for n, a in enumerate(sanitize_list(items), start=1):
        name, detail, where = a["requirement"], a["detail"], a["where"]
        if a["kind"] == "language":
            if not any(lg["name"].lower() == name.lower() for lg in p["languages"]):
                p["languages"].append({"id": f"answer-{n}", "name": name, "proficiency": detail[:MAX_LEVEL]})
            continue
        skill = next((s for s in p["skills"] if s["name"].lower() == name.lower()), None)
        if skill is None:
            skill = {"id": f"answer-{n}", "name": name, "category": "", "proficiency": "", "last_used": "",
                     "aliases": "", "evidence_experience_ids": [], "evidence_project_ids": []}
            p["skills"].append(skill)
        kind, _, eid = where.partition(":")
        target = exps.get(eid) if kind == "exp" else projs.get(eid) if kind == "proj" else None
        if target is None:
            continue
        if name.lower() not in {t.lower() for t in target["technologies"]}:
            target["technologies"] = [*target["technologies"], name]
        link = "evidence_experience_ids" if kind == "exp" else "evidence_project_ids"
        if eid not in skill[link]:
            skill[link] = [*skill[link], eid]
        if not detail:
            continue
        if kind == "exp":
            line = styled(detail, [b["text"] for b in target["bullets"]])
            target["bullets"] = [*target["bullets"],
                                 {"id": f"answer-{n}", "text": line, "evidence_note": ANSWER_NOTE, "metric": ""}]
        else:
            line = styled(detail, _lines(target["description"]))
            target["description"] = (target["description"].rstrip() + "\n" + line).strip()
    return p


def answer_lines(profile: dict, tailored: dict, recorded: list[str]) -> set[str]:
    """Achievement lines that came from job-match answers, as match.line_key()s: lines recorded on the analysis,
    profile bullets marked when they were added, and lines a resume-only overlay added."""
    from app.modules.jobmatch.match import line_key

    out = {line_key(x) for x in recorded}
    for e in tailored["experiences"]:
        out |= {line_key(b["text"]) for b in e["bullets"] if b.get("evidence_note") == ANSWER_NOTE}
    before = {x["id"]: {line_key(ln) for ln in _lines(x["description"])} for x in profile["projects"]}
    for x in tailored["projects"]:
        out |= {line_key(ln) for ln in _lines(x["description"]) if line_key(ln) not in before.get(x["id"], set())}
    return out


# ---------------------------------------------------------------- answers saved to Career DNA
def _next_order(db: Session, model, owner_id: uuid.UUID) -> int:
    current = db.scalar(select(func.max(model.sort_order)).where(model.owner_id == owner_id))
    return 0 if current is None else current + 1


def apply_to_profile(db: Session, owner_id: uuid.UUID, answers: dict, qs: list[dict]) -> dict:
    """Write "yes" answers to the owner's Career DNA (the caller commits). Roles and projects are looked up among
    the owner's own entries only; anything else falls back to the Skills list."""
    by_key = {q["key"]: q for q in qs}
    res: dict = {"yes": [], "no": [], "skills": 0, "achievements": 0, "tools": 0, "lines": []}
    exps = {str(e.id): e for e in db.scalars(select(pm.Experience).where(pm.Experience.owner_id == owner_id))}
    projs = {str(x.id): x for x in db.scalars(select(pm.Project).where(pm.Project.owner_id == owner_id))}
    skills = {s.name.lower(): s for s in db.scalars(select(pm.Skill).where(pm.Skill.owner_id == owner_id))}
    langs = {n.lower() for n in db.scalars(select(pm.Language.name).where(pm.Language.owner_id == owner_id))}
    for key, a in answers.items():
        q = by_key.get(key)
        answer = (a or {}).get("answer", "")
        if not q or answer not in ("yes", "no"):
            continue
        name = q["requirement"]
        if answer == "no":
            res["no"].append(name)
            continue
        res["yes"].append(name)
        detail = clean(str(a.get("detail") or ""))
        if q["kind"] == "language":
            # A spoken language belongs in Languages, with the level in the user's words if they gave one.
            if name.lower() not in langs:
                db.add(pm.Language(owner_id=owner_id, name=name[:80], proficiency=detail[:MAX_LEVEL],
                                   sort_order=_next_order(db, pm.Language, owner_id)))
                db.flush()
                langs.add(name.lower())
                res["skills"] += 1
            continue
        skill = skills.get(name.lower())
        if skill is None:
            skill = pm.Skill(owner_id=owner_id, name=name[:120], sort_order=_next_order(db, pm.Skill, owner_id))
            db.add(skill)
            db.flush()
            skills[name.lower()] = skill
            res["skills"] += 1
        kind, _, eid = str(a.get("where") or "skills").partition(":")
        target = exps.get(eid) if kind == "exp" else projs.get(eid) if kind == "proj" else None
        if target is None:
            continue
        if name.lower() not in {t.lower() for t in target.technologies} and len(target.technologies) < 50:
            target.technologies = [*target.technologies, name[:80]]
            res["tools"] += 1
        linked = {ev.experience_id if kind == "exp" else ev.project_id for ev in skill.evidence}
        if target.id not in linked:
            skill.evidence.append(pm.SkillEvidence(experience_id=target.id) if kind == "exp"
                                  else pm.SkillEvidence(project_id=target.id))
        detail = detail[:MAX_DETAIL]
        if not detail:
            continue
        if kind == "exp":
            if len(target.bullets) >= 30:
                continue
            line = styled(detail, [b.text for b in target.bullets])
            order = max((b.sort_order for b in target.bullets), default=-1) + 1
            target.bullets.append(pm.ExperienceBullet(text=line, evidence_note=ANSWER_NOTE, sort_order=order))
        else:
            line = styled(detail, _lines(target.description))
            description = (target.description.rstrip() + "\n" + line).strip()
            if len(description) > 2000:
                continue
            target.description = description
        res["achievements"] += 1
        res["lines"].append(line)
    db.flush()
    return res
