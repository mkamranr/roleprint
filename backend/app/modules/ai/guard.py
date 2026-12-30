"""Factuality guard for AI-generated text (spec §7.4).

Generated wording is compared with the source it was derived from. Anything that looks like a new fact —
a number, a skill/tool name, an expertise claim, or a removed placeholder — is flagged. Flagged text is
never saved unless the user explicitly confirms it is true.
"""
from __future__ import annotations

import re
from functools import lru_cache

from app.modules.jobmatch.lexicon import build_matcher, find_terms

_NUM = re.compile(r"(?<![\w.])[$€£]?\d[\d,]*(?:\.\d+)?\s*(?:%|k\b|m\b|x\b|million|billion)?", re.I)
_STRENGTH = re.compile(
    r"\b(expert|expertise|extensive experience|deep experience|world[- ]class|mastery|master of|guru|"
    r"thought leader|leading authority|unparalleled|proven track record)\b", re.I)
_PLACEHOLDER = re.compile(r"\[[^\]\n]{3,}\]")


@lru_cache(maxsize=1)
def _base_matcher():
    return build_matcher()


def _numbers(text: str) -> set[str]:
    out = set()
    for m in _NUM.finditer(text):
        n = re.sub(r"[,\s$€£]", "", m.group(0)).lower()
        n = re.sub(r"(million|billion|k|m|x)$", "", n)
        if n:
            out.add(n.rstrip("%"))
    return out


def _stem_in_source(term: str, src_lower: str) -> bool:
    """'Mentoring' is supported by 'mentored'; only for plain single words, so tool names stay exact."""
    t = term.lower()
    if not re.fullmatch(r"[a-z]{5,}", t):
        return False
    stem = re.sub(r"(ing|ment|ed|er|s)$", "", t)
    return len(stem) >= 4 and re.search(rf"\b{re.escape(stem)}", src_lower) is not None


def check(new_text: str, source_text: str, *, extra_terms: tuple[str, ...] = ()) -> list[str]:
    """Return human-readable flags for facts in ``new_text`` that are not supported by ``source_text``."""
    flags: list[str] = []
    src_nums = _numbers(source_text)
    added = sorted(_numbers(new_text) - src_nums)
    if added:
        flags.append("Adds numbers that are not in your original: " + ", ".join(added[:5]))
    matcher = build_matcher(extra_terms) if extra_terms else _base_matcher()
    src_terms = {t.lower() for t in find_terms(source_text, matcher)}
    src_lower = source_text.lower()
    new_terms = [t for t in find_terms(new_text, matcher)
                 if t.lower() not in src_terms and not _stem_in_source(t, src_lower)]
    if new_terms:
        flags.append("Mentions skills or tools not in the source: " + ", ".join(new_terms[:6]))
    claims = {m.group(0).lower() for m in _STRENGTH.finditer(new_text)} - \
        {m.group(0).lower() for m in _STRENGTH.finditer(source_text)}
    if claims:
        flags.append("Adds an expertise claim: " + ", ".join(sorted(claims)))
    missing = [p for p in _PLACEHOLDER.findall(source_text) if p not in new_text]
    if missing:
        flags.append("Removes a placeholder you still need to fill: " + missing[0][:60])
    return flags


def profile_corpus(profile: dict) -> str:
    """All confirmed Career DNA text, used as the widest allowed source for summaries and letters."""
    p = profile["profile"]
    parts = [p.get("headline", ""), p.get("summary", "")]
    for e in profile["experiences"]:
        parts += [e["title"], e["employer"], e.get("description", ""), " ".join(e.get("technologies", []))]
        parts += [b["text"] for b in e["bullets"]]
    for pr in profile["projects"]:
        parts += [pr["name"], pr.get("role", ""), pr.get("description", ""), " ".join(pr.get("technologies", []))]
    for ed in profile["education"]:
        parts += [ed["qualification"], ed["institution"], ed.get("field_of_study", ""), ed.get("details", "")]
    for c in profile["certifications"]:
        parts += [c["name"], c.get("issuer", "")]
    parts += [s["name"] for s in profile["skills"]]
    parts += [lg["name"] for lg in profile.get("languages", [])]  # spoken languages are vocabulary terms too
    return "\n".join(x for x in parts if x)


def without_placeholders(text: str) -> str:
    """Wide sources (the whole letter) must not make one paragraph answer for another paragraph's placeholders;
    callers check each paragraph's own placeholders separately."""
    return _PLACEHOLDER.sub(" ", text)
