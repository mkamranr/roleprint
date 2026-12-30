"""AI orchestration: policy, provider resolution, consent, quotas, actions and approved apply.

AI is a convenience layer. Nothing here is needed for saving, editing, rendering or exporting, and every
change produced by a model is only a suggestion until the user approves it through ``apply_*``.
"""
from __future__ import annotations

import copy
import json
import re
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.crypto import decrypt_secret, encrypt_secret, mask_secret
from app.core.exceptions import AppError, Conflict, Forbidden, NotFound, RateLimited
from app.core.security import rate_limiter
from app.modules.ai import guard, prompts
from app.modules.ai.models import AIPolicy, AIProvider, AIUsage
from app.modules.ai.providers import (KINDS, PRESETS, ProviderConfig, ProviderError, complete, normalize_reasoning,
                                      validate_base_url)
from app.modules.audit.models import record_audit
from app.modules.countries.catalog import get_pack
from app.modules.coverletters import service as letters
from app.modules.identity.models import User, UserSettings
from app.modules.jobmatch import service as jobs
from app.modules.profiles.service import full_profile
from app.modules.resumes import service as resumes

ACTIONS = ("summary", "bullets", "tailor", "country", "cover_letter", "interview", "gap_bullet")
ENV_REF = "env"


# ---------------------------------------------------------------- policy
def get_policy(db: Session) -> AIPolicy:
    p = db.scalar(select(AIPolicy).limit(1))
    if p is None:
        s = get_settings()
        p = AIPolicy(enabled=True, allow_user_providers=s.ai_allow_user_providers,
                     user_daily_limit=s.ai_user_daily_limit, global_daily_limit=s.ai_global_daily_limit)
        db.add(p)
        db.flush()
    return p


def policy_out(p: AIPolicy) -> dict:
    s = get_settings()
    return {"installation_enabled": s.ai_enabled, "enabled": p.enabled,
            "allow_user_providers": p.allow_user_providers, "user_daily_limit": p.user_daily_limit,
            "global_daily_limit": p.global_daily_limit, "allow_private_endpoints": s.ai_allow_private_endpoints}


def update_policy(db: Session, admin: User, data: dict) -> AIPolicy:
    p = get_policy(db)
    for k, v in data.items():
        if v is not None:
            setattr(p, k, v)
    record_audit(db, "ai.policy_updated", actor_id=admin.id, entity_type="ai_policy", entity_id=p.id,
                 meta={k: v for k, v in data.items() if v is not None})
    db.commit()
    return p


def ai_active(db: Session) -> bool:
    return get_settings().ai_enabled and get_policy(db).enabled


# ---------------------------------------------------------------- providers
def _env_provider() -> ProviderConfig | None:
    s = get_settings()
    if not (s.ai_provider and s.ai_base_url and s.ai_model) or s.ai_provider not in KINDS:
        return None
    return ProviderConfig(ref=ENV_REF, label="Installation default", kind=s.ai_provider,
                          base_url=s.ai_base_url.rstrip("/"), model=s.ai_model, api_key=s.ai_api_key,
                          timeout_seconds=s.ai_timeout_seconds, max_output_tokens=s.ai_max_output_tokens,
                          reasoning=normalize_reasoning(s.ai_reasoning))


def provider_out(p: AIProvider) -> dict:
    return {"id": str(p.id), "scope": p.scope, "label": p.label, "kind": p.kind, "base_url": p.base_url,
            "model": p.model, "has_key": bool(p.api_key_enc), "key_hint": p.api_key_hint,
            "timeout_seconds": p.timeout_seconds, "max_output_tokens": p.max_output_tokens,
            "temperature": p.temperature, "json_mode": p.json_mode, "reasoning": normalize_reasoning(p.reasoning),
            "enabled": p.enabled, "updated_at": p.updated_at}


def _config(p: AIProvider) -> ProviderConfig:
    return ProviderConfig(ref=str(p.id), label=p.label, kind=p.kind, base_url=p.base_url, model=p.model,
                          api_key=decrypt_secret(p.api_key_enc), timeout_seconds=p.timeout_seconds,
                          max_output_tokens=p.max_output_tokens, temperature=p.temperature, json_mode=p.json_mode,
                          reasoning=normalize_reasoning(p.reasoning))


def list_providers(db: Session, *, scope: str, owner_id: uuid.UUID | None = None) -> list[AIProvider]:
    q = select(AIProvider).where(AIProvider.scope == scope)
    if scope == "user":
        q = q.where(AIProvider.owner_id == owner_id)
    return list(db.scalars(q.order_by(AIProvider.created_at)))


def _get_provider(db: Session, provider_id: uuid.UUID, *, scope: str, owner_id: uuid.UUID | None) -> AIProvider:
    p = db.get(AIProvider, provider_id)
    if p is None or p.scope != scope or (scope == "user" and p.owner_id != owner_id):
        raise NotFound("Provider not found.")
    return p


def _private_allowed(scope: str) -> bool:
    return scope == "global" or get_settings().ai_allow_private_endpoints


def save_provider(db: Session, actor: User, data: dict, *, scope: str,
                  provider_id: uuid.UUID | None = None) -> AIProvider:
    owner_id = actor.id if scope == "user" else None
    if scope == "user" and not get_policy(db).allow_user_providers:
        raise Forbidden("Personal AI providers are turned off on this installation.", code="user_providers_disabled")
    p = _get_provider(db, provider_id, scope=scope, owner_id=owner_id) if provider_id else None
    if p is None:
        if scope == "user" and len(list_providers(db, scope="user", owner_id=owner_id)) >= 5:
            raise AppError("You can add up to 5 providers.", code="too_many_providers")
        p = AIProvider(scope=scope, owner_id=owner_id)
        db.add(p)
    key = data.pop("api_key", None)
    if data.get("kind") is not None and data["kind"] not in KINDS:
        raise AppError("Unknown provider type.", code="invalid_provider")
    if data.get("base_url") is not None:
        try:
            data["base_url"] = validate_base_url(data["base_url"], allow_private=_private_allowed(scope))
        except ProviderError as e:
            raise AppError(e.message, code=e.code) from None
    for k, v in data.items():
        if v is not None:
            setattr(p, k, v)
    if key is not None:  # "" clears the key; None keeps it
        p.api_key_enc = encrypt_secret(key)
        p.api_key_hint = mask_secret(key)
    if not (p.label and p.kind and p.base_url and p.model):
        raise AppError("Label, type, base URL and model are required.", code="incomplete_provider")
    db.flush()
    record_audit(db, "ai.provider_saved", actor_id=actor.id, entity_type="ai_provider", entity_id=p.id,
                 meta={"scope": scope, "kind": p.kind, "model": p.model, "key_changed": key is not None})
    db.commit()
    return p


def delete_provider(db: Session, actor: User, provider_id: uuid.UUID, *, scope: str) -> None:
    p = _get_provider(db, provider_id, scope=scope, owner_id=actor.id if scope == "user" else None)
    record_audit(db, "ai.provider_deleted", actor_id=actor.id, entity_type="ai_provider", entity_id=p.id,
                 meta={"scope": scope})
    db.delete(p)
    db.commit()


def test_provider(db: Session, actor: User, provider_id: uuid.UUID, *, scope: str) -> dict:
    """Send one tiny request with the saved settings (nothing from the user's profile) and report the details:
    model, response time, a reply excerpt, reasoning, token usage and any adjustments that were needed."""
    p = _get_provider(db, provider_id, scope=scope, owner_id=actor.id if scope == "user" else None)
    if not rate_limiter.hit(f"ai-test:{actor.id}", 6):
        raise RateLimited("Too many connection tests. Please wait a minute.")
    cfg = _config(p)
    cfg.max_output_tokens = min(cfg.max_output_tokens, 200)
    notes = []
    if not p.enabled:
        notes.append("Note: this provider is not enabled, so it is not offered to users yet." if scope == "global"
                     else "Note: this provider is disabled, so it is not used yet.")
    try:
        validate_base_url(cfg.base_url, allow_private=_private_allowed(scope))
        out = complete(cfg, "You are a connection test. Reply with JSON only.", prompts.user_message("ping", {}),
                       schema=prompts.json_schema("ping"))
    except ProviderError as e:
        return {"ok": False, "code": e.code, "message": e.message,
                "details": [f"Model: {cfg.model}", f"Error code: {e.code}", *notes]}
    secs = out.duration_ms / 1000
    data = prompts.extract_json(out.text)
    excerpt = (json.dumps(data, ensure_ascii=False) if data is not None else out.text.strip())[:60]
    details = [
        f"Model: {out.model or cfg.model}",
        f"Response time: {secs:.1f} s",
        f"Reply: {excerpt or '(empty)'}",
        "Reasoning / thinking: " + (("used by this model" + (f" ({out.reasoning_tokens} tokens)"
                                                              if out.reasoning_tokens else ""))
                                    if out.reasoned else "not detected"),
    ]
    if out.input_tokens or out.output_tokens:
        details.append(f"Tokens: {out.input_tokens} in, {out.output_tokens} out")
    details += [f"Adjusted: {n}" for n in out.notes]
    if secs > 10 or out.reasoned:
        details.append(f"Tip: real requests are about 10–20× larger than this test. With a slow or reasoning model, "
                       f"keep the timeout well above this time (now {cfg.timeout_seconds} s), or lower the "
                       "Reasoning level.")
    details += notes
    try:
        prompts.parse("ping", out.text)
        message = "Connection works: the model answered in the expected format."
    except prompts.InvalidOutput:
        message = "Connected, but the model didn't return clean JSON. Larger or instruction-tuned models work better."
    return {"ok": True, "message": message, "duration_ms": out.duration_ms, "details": details,
            "model": out.model or cfg.model, "reasoned": out.reasoned, "reasoning_tokens": out.reasoning_tokens,
            "input_tokens": out.input_tokens, "output_tokens": out.output_tokens, "adjustments": out.notes}


# ---------------------------------------------------------------- per-user resolution
def _settings(db: Session, user: User) -> UserSettings:
    if user.settings is None:
        user.settings = UserSettings()
        db.flush()
    return user.settings


def _choices(db: Session, user: User) -> list[dict]:
    out = []
    env = _env_provider()
    if env:
        out.append({"ref": ENV_REF, "label": env.label, "kind": env.kind, "model": env.model, "scope": "global",
                    "local": False})
    for p in list_providers(db, scope="global"):
        if p.enabled:
            out.append({"ref": str(p.id), "label": p.label, "kind": p.kind, "model": p.model, "scope": "global"})
    if get_policy(db).allow_user_providers:
        for p in list_providers(db, scope="user", owner_id=user.id):
            if p.enabled:
                out.append({"ref": str(p.id), "label": p.label, "kind": p.kind, "model": p.model, "scope": "user"})
    return out


def _resolve(db: Session, user: User) -> ProviderConfig | None:
    st = _settings(db, user)
    choices = _choices(db, user)
    if not choices:
        return None
    ref = st.ai_provider_ref if any(c["ref"] == st.ai_provider_ref for c in choices) else choices[0]["ref"]
    if ref == ENV_REF:
        return _env_provider()
    p = db.get(AIProvider, uuid.UUID(ref))
    return _config(p) if p else None


def _today_start() -> datetime:
    now = datetime.now(timezone.utc)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def _used_today(db: Session, owner_id: uuid.UUID | None = None) -> int:
    q = select(func.count()).select_from(AIUsage).where(AIUsage.created_at >= _today_start())
    if owner_id:
        q = q.where(AIUsage.owner_id == owner_id)
    return db.scalar(q) or 0


def _unavailable(db: Session, user: User, cfg: ProviderConfig | None) -> tuple[str, str]:
    """(code, reason) saying exactly what is missing before AI can be used, or ("", "") when nothing is.
    Consent is not included: the consent card explains it where AI is used."""
    s = get_settings()
    policy = get_policy(db)
    if not s.ai_enabled:
        return ("ai_disabled", "AI assistance is turned off on this installation (AI_ENABLED=false in the server "
                               "settings). Everything else works without it.")
    if not policy.enabled:
        return ("ai_disabled", "AI assistance is switched off by an administrator (Admin → AI). Everything else "
                               "works without it.")
    if not _settings(db, user).ai_enabled:
        return ("ai_not_enabled", "AI assistance is off for your account. Turn it on in Settings → AI assistance.")
    if cfg is None:
        own = " You can also add your own provider in Settings → AI assistance." if policy.allow_user_providers else ""
        if any(not p.enabled for p in list_providers(db, scope="global")):
            return ("no_provider", "The site's AI provider is saved but not enabled yet (an administrator can "
                                   "enable it in Admin → AI)." + own)
        if policy.allow_user_providers and list_providers(db, scope="user", owner_id=user.id):
            return ("no_provider", "Your own AI provider is saved but disabled. Enable it in Settings → AI "
                                   "assistance.")
        return ("no_provider", "No AI provider is configured yet." + own)
    return ("", "")


def status(db: Session, user: User) -> dict:
    s = get_settings()
    policy = get_policy(db)
    st = _settings(db, user)
    cfg = _resolve(db, user) if s.ai_enabled and policy.enabled else None
    reason_code, reason = _unavailable(db, user, cfg)
    db.commit()
    return {
        "available": s.ai_enabled and policy.enabled,
        "reason_code": reason_code,
        "reason": reason,
        "enabled": st.ai_enabled,
        "redact_contact": st.redact_contact_for_ai,
        "allow_user_providers": policy.allow_user_providers,
        "allow_private_endpoints": s.ai_allow_private_endpoints,
        "providers": _choices(db, user) if s.ai_enabled and policy.enabled else [],
        "selected": {"ref": cfg.ref, "label": cfg.label, "kind": cfg.kind, "model": cfg.model,
                     "base_url": cfg.base_url} if cfg else None,
        "consented": bool(cfg and st.ai_consent_ref == cfg.ref and st.ai_consent_at),
        "used_today": _used_today(db, user.id),
        "daily_limit": policy.user_daily_limit,
        "presets": PRESETS,
    }


def update_preferences(db: Session, user: User, data: dict) -> dict:
    st = _settings(db, user)
    if "provider_ref" in data and data["provider_ref"] is not None:
        ref = data["provider_ref"]
        if ref and not any(c["ref"] == ref for c in _choices(db, user)):
            raise AppError("That provider isn't available.", code="invalid_provider")
        st.ai_provider_ref = ref
    if data.get("enabled") is not None:
        st.ai_enabled = bool(data["enabled"]) and ai_active(db)
    if data.get("redact_contact") is not None:
        st.redact_contact_for_ai = bool(data["redact_contact"])
    db.commit()
    return status(db, user)


def give_consent(db: Session, user: User, provider_ref: str) -> dict:
    cfg = _resolve(db, user)
    if cfg is None or cfg.ref != provider_ref:
        raise AppError("Select an available provider first.", code="invalid_provider")
    st = _settings(db, user)
    st.ai_consent_ref = cfg.ref
    st.ai_consent_at = datetime.now(timezone.utc)
    st.ai_enabled = True
    record_audit(db, "ai.consent_given", actor_id=user.id, entity_type="user", entity_id=user.id,
                 meta={"provider_kind": cfg.kind, "model": cfg.model, "host": re.sub(r"^https?://", "", cfg.base_url).split("/")[0]})
    db.commit()
    return status(db, user)


def withdraw_consent(db: Session, user: User) -> dict:
    st = _settings(db, user)
    st.ai_consent_ref, st.ai_consent_at, st.ai_enabled = "", None, False
    record_audit(db, "ai.consent_withdrawn", actor_id=user.id, entity_type="user", entity_id=user.id)
    db.commit()
    return status(db, user)


# ---------------------------------------------------------------- redaction
class Redactor:
    """Replace contact details with tokens before sending and restore them in the reply."""

    _EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
    _PHONE = re.compile(r"(?<!\w)\+?\d[\d ()\-.]{7,}\d(?!\w)")

    def __init__(self, profile: dict, enabled: bool):
        p = profile["profile"]
        self.enabled = enabled
        self.pairs = [(v, t) for v, t in ((p.get("full_name", ""), "[NAME]"), (p.get("email", ""), "[EMAIL]"),
                                         (p.get("phone", ""), "[PHONE]"), (p.get("location", ""), "[LOCATION]"))
                      if v and len(v) >= 3]

    def __call__(self, obj):
        if not self.enabled:
            return obj
        if isinstance(obj, str):
            for v, t in self.pairs:
                obj = obj.replace(v, t)
            return self._PHONE.sub("[PHONE]", self._EMAIL.sub("[EMAIL]", obj))
        if isinstance(obj, list):
            return [self(x) for x in obj]
        if isinstance(obj, dict):
            return {k: self(v) for k, v in obj.items()}
        return obj

    def restore(self, text: str) -> str:
        if not self.enabled:
            return text
        for v, t in self.pairs:
            text = text.replace(t, v)
        return text


# ---------------------------------------------------------------- context builders
def _section(content: dict, section_id: str) -> dict:
    for s in content.get("sections", []):
        if s["id"] == section_id:
            return s
    raise NotFound("Section not found.")


def _item(section: dict, item_id: str) -> dict:
    for it in section.get("items", []):
        if it["id"] == item_id:
            return it
    raise NotFound("Item not found.")


def _item_source(it: dict) -> str:
    return "\n".join([it.get("title", ""), it.get("subtitle", ""), it.get("text", ""),
                      " ".join(it.get("technologies", [])), *it.get("bullets", [])])


def _build(db: Session, user: User, action: str, params: dict) -> tuple[dict, dict]:
    """Return (data sent to the model, private context used to post-process the reply)."""
    oid = user.id
    if action in ("summary", "bullets", "tailor", "country"):
        rid = params.get("resume_id")
        if not rid:
            raise AppError("Choose a resume.", code="missing_resume")
        r = resumes.get_owned(db, oid, uuid.UUID(str(rid)))
        content = r.content
        exp = [s for s in content.get("sections", []) if s["type"] in ("experience", "projects") and s["visible"]]
        if action == "summary":
            summ = next((s for s in content["sections"] if s["type"] == "summary"), None)
            if summ is None:
                raise AppError("Add a summary section to this resume first.", code="no_summary_section")
            skills = [it["title"] for s in content["sections"] if s["type"] == "skills" for it in s["items"]
                      if it.get("visible", True)][:25]
            data = {"target_role": r.target_role, "headline": content.get("header", {}).get("headline", ""),
                    "current_summary": summ.get("text", ""),
                    "experience": [{"title": it["title"], "organisation": it["subtitle"],
                                    "dates": f"{it['start_date']} – {'present' if it['is_current'] else it['end_date']}",
                                    "bullets": it["bullets"][:4]}
                                   for s in exp for it in s["items"] if it.get("visible", True)][:5],
                    "skills": skills}
            return data, {"resume": r, "section": summ}
        if action == "bullets":
            sec = _section(content, str(params.get("section_id", "")))
            it = _item(sec, str(params.get("item_id", "")))
            if not it["bullets"]:
                raise AppError("This entry has no bullets to improve yet.", code="no_bullets")
            data = {"role": it["title"], "organisation": it["subtitle"], "technologies": it["technologies"],
                    "bullets": [{"index": i, "text": b} for i, b in enumerate(it["bullets"])]}
            return data, {"resume": r, "section": sec, "item": it}
        if action == "tailor":
            aid = params.get("job_analysis_id")
            if not aid:
                raise AppError("Choose a job analysis.", code="missing_job_analysis")
            a = jobs.get_owned(db, oid, uuid.UUID(str(aid)))
            reqs = a.result.get("requirements", [])
            supported = [q["text"][:300] for q in reqs if q["status"] == "supported"][:12]
            not_ok = sorted({t for q in reqs if q["status"] != "supported" for t in q.get("terms", [])
                             if (q.get("term_status") or {}).get(t) != "supported"})[:20]
            items = [{"item_id": it["id"], "role": it["title"], "organisation": it["subtitle"],
                      "bullets": [{"index": i, "text": b} for i, b in enumerate(it["bullets"])]}
                     for s in exp for it in s["items"] if it.get("visible", True) and it["bullets"]][:6]
            if not items:
                raise AppError("This resume has no experience bullets to tailor.", code="no_bullets")
            data = {"job_title": a.title, "supported_requirements": supported, "do_not_claim": not_ok,
                    "items": items}
            return data, {"resume": r, "do_not_claim": not_ok}
        # country
        code = (params.get("country_code") or r.target_country or "").upper()
        pack = get_pack(code)
        if not pack:
            raise AppError("Choose a target country first.", code="missing_country")
        header = content.get("header", {})
        data = {"country": pack["name"], "conventions": {
            "document_name": pack["doc_label"], "paper": pack["paper"], "spelling": pack["spelling"],
            "date_format": pack["date_format"], "typical_length": pack["length"],
            "recommended_section_order": pack["section_order"],
            "guidance": [f"{x['title']}: {x['guidance']}" for x in pack["rules"]]},
            "resume": {"sections": [{"type": s["type"], "title": s["title"], "visible": s["visible"],
                                     "entries": len(s.get("items", []))} for s in content.get("sections", [])],
                       "header_fields_present": [k for k in ("email", "phone", "location", "headline")
                                                 if header.get(k)] + (["links"] if header.get("links") else [])}}
        return data, {"resume": r}
    if action == "cover_letter":
        c = letters.get_owned(db, oid, uuid.UUID(str(params.get("cover_letter_id", ""))))
        paras = c.content.get("paragraphs", [])
        if not any(p.strip() for p in paras):
            raise AppError("Write or generate a draft first.", code="empty_letter")
        app_role = c.title
        data = {"role": app_role, "company": c.content.get("recipient", {}).get("company", ""),
                "paragraphs": [{"index": i, "text": p} for i, p in enumerate(paras)],
                "facts": [s["text"] for s in (c.sources or [])][:12]}
        return data, {"letter": c}
    if action == "interview":
        a = jobs.get_owned(db, oid, uuid.UUID(str(params.get("job_analysis_id", ""))))
        reqs = [{"requirement": q["text"][:300], "status": q["status"], "priority": q["priority"],
                 "evidence": [e.get("snippet") or e.get("label", "") for e in q.get("evidence", [])[:2]]}
                for q in a.result.get("requirements", [])][:15]
        return {"job_title": a.title, "company": a.company, "requirements": reqs}, {"analysis": a}
    if action == "gap_bullet":
        return _build_gap_bullet(db, oid, params)
    raise NotFound("Unknown AI action.")


def _build_gap_bullet(db: Session, oid: uuid.UUID, params: dict) -> tuple[dict, dict]:
    """"What did you do?" for a job-match question, drafted for the chosen role or project. The requirement and
    the job's wording come from the stored analysis (by question key), never from the client."""
    from app.modules.jobmatch import answers as gap

    if not params.get("job_analysis_id"):
        raise AppError("Choose a job analysis.", code="missing_job_analysis")
    a = jobs.get_owned(db, oid, uuid.UUID(str(params["job_analysis_id"])))
    state = a.answers or {}
    real = full_profile(db, oid)
    q = next((x for x in gap.questions(a.result, real, state) if x["key"] == params.get("question_key")), None)
    if q is None or q["kind"] == "language":
        raise AppError("This question can no longer be answered here. Reload the page and try again.",
                       code="unknown_question", status_code=422)
    # Experience confirmed for this tailored resume only counts as facts for this request.
    profile = gap.overlay(real, list((state.get("resume_answers") or {}).values()))
    kind, _, eid = str(params.get("where") or "").partition(":")
    pool = profile["experiences"] if kind == "exp" else profile["projects"] if kind == "proj" else []
    target = next((x for x in pool if x["id"] == eid), None)
    if target is None:
        raise AppError("Choose a role or project first, so the AI knows where the bullet goes.",
                       code="choose_place", status_code=422)
    if kind == "exp":
        siblings = [b["text"] for b in target["bullets"]]
        tgt = {"kind": "role", "title": target["title"], "organisation": target["employer"],
               "dates": f"{target['start_date'] or '?'} – {'present' if target['is_current'] else target['end_date'] or '?'}",
               "current": bool(target["is_current"]), "description": target["description"][:400],
               "existing_bullets": siblings[:12], "tools": target["technologies"]}
        label = f"{target['title']} · {target['employer']}"
    else:
        siblings = gap._lines(target["description"])
        tgt = {"kind": "project", "title": target["name"], "role": target["role"], "current": False,
               "existing_bullets": siblings[:12], "tools": target["technologies"]}
        label = target["name"]
    draft = gap.clean(str(params.get("draft") or ""))[:gap.MAX_DETAIL]
    others = [{"title": e["title"], "organisation": e["employer"], "bullets": [b["text"] for b in e["bullets"]][:4]}
              for e in profile["experiences"] if e["id"] != eid][:5]
    data = {"job_title": a.title, "requirement": q["requirement"], "job_says": q["context"], "target": tgt,
            "draft": draft, "other_experience": others, "skills": [s["name"] for s in profile["skills"]][:30]}
    source = "\n".join([guard.profile_corpus(profile), draft, q["requirement"]])
    return data, {"requirement": q["requirement"], "siblings": siblings, "source": source, "label": label}


# ---------------------------------------------------------------- run
def _gate(db: Session, user: User) -> ProviderConfig:
    cfg = _resolve(db, user) if ai_active(db) else None
    code, reason = _unavailable(db, user, cfg)
    if code == "no_provider":
        raise AppError(reason, code=code)
    if code:
        raise Forbidden(reason, code=code)
    assert cfg is not None
    st = _settings(db, user)
    if not (st.ai_consent_ref == cfg.ref and st.ai_consent_at):
        raise Forbidden("Review what will be shared and give consent for this provider first.",
                        code="ai_consent_required", details={"provider": cfg.label})
    return cfg


def _record(db: Session, user: User, cfg: ProviderConfig, action: str, status_: str, out=None) -> None:
    db.add(AIUsage(owner_id=user.id, provider_ref=cfg.ref, provider_kind=cfg.kind, model=cfg.model[:200],
                   action=action, status=status_, input_tokens=getattr(out, "input_tokens", 0),
                   output_tokens=getattr(out, "output_tokens", 0), duration_ms=getattr(out, "duration_ms", 0)))
    record_audit(db, "ai.action", actor_id=user.id, entity_type="ai", meta={
        "action": action, "status": status_, "provider_kind": cfg.kind, "model": cfg.model[:100],
        "input_tokens": getattr(out, "input_tokens", 0), "output_tokens": getattr(out, "output_tokens", 0)})
    db.commit()


def preview(db: Session, user: User, action: str, params: dict) -> dict:
    """Exactly what would be sent, so the user can review it before consenting or running."""
    if action not in ACTIONS:
        raise NotFound("Unknown AI action.")
    cfg = _resolve(db, user) if ai_active(db) else None
    data, _ = _build(db, user, action, params)
    redact = Redactor(full_profile(db, user.id), _settings(db, user).redact_contact_for_ai)
    return {"action": action, "provider": {"label": cfg.label, "model": cfg.model, "kind": cfg.kind} if cfg else None,
            "data": redact(data), "redacted": redact.enabled}


def run(db: Session, user: User, action: str, params: dict) -> dict:
    if action not in ACTIONS:
        raise NotFound("Unknown AI action.")
    cfg = _gate(db, user)
    policy = get_policy(db)
    if not rate_limiter.hit(f"ai:{user.id}", 10):
        raise RateLimited("Too many AI requests in a short time. Please wait a minute.")
    if _used_today(db, user.id) >= policy.user_daily_limit:
        raise RateLimited(f"You've reached today's limit of {policy.user_daily_limit} AI requests.",
                          code="ai_quota_exceeded")
    if _used_today(db) >= policy.global_daily_limit:
        raise RateLimited("The installation's daily AI limit has been reached. Try again tomorrow.",
                          code="ai_quota_exceeded")
    data, ctx = _build(db, user, action, params)
    profile = full_profile(db, user.id)
    redact = Redactor(profile, _settings(db, user).redact_contact_for_ai)
    try:
        # Re-check at call time: DNS may now point somewhere else than when the provider was saved.
        scope = "global" if cfg.ref == ENV_REF else _scope_of(db, cfg.ref)
        validate_base_url(cfg.base_url, allow_private=_private_allowed(scope))
        out = complete(cfg, prompts.SYSTEM, prompts.user_message(action, redact(data)),
                       schema=prompts.json_schema(action))
    except ProviderError as e:
        _record(db, user, cfg, action, e.code)
        raise AppError(e.message, code=e.code, status_code=502) from None
    try:
        parsed = prompts.parse(action, redact.restore(out.text))
    except prompts.InvalidOutput:
        _record(db, user, cfg, action, "invalid_output", out)
        raise AppError("The AI reply didn't match the expected format, so nothing was used. Try again or "
                       "choose a more capable model.", code="ai_invalid_output", status_code=502) from None
    _record(db, user, cfg, action, "ok", out)
    result = _postprocess(action, parsed.model_dump(), data, ctx, profile)
    return {"action": action, "provider": {"label": cfg.label, "model": cfg.model}, "result": result}


def _scope_of(db: Session, ref: str) -> str:
    try:
        p = db.get(AIProvider, uuid.UUID(ref))
    except ValueError:
        return ""
    return p.scope if p else ""


def _postprocess(action: str, out: dict, data: dict, ctx: dict, profile: dict) -> dict:
    """Attach originals and factuality flags; drop suggestions that point at nothing or change nothing."""
    corpus = guard.profile_corpus(profile)
    if action == "summary":
        original = ctx["section"].get("text", "")
        source = original + "\n" + corpus
        return {"section_id": ctx["section"]["id"], "original": original, "text": out["summary"],
                "rationale": out["rationale"], "flags": guard.check(out["summary"], source),
                "ask_user": out["ask_user"]}
    if action == "bullets":
        it = ctx["item"]
        src = _item_source(it)
        sugg = []
        for s in out["suggestions"]:
            if s["index"] < len(it["bullets"]) and s["text"].strip() != it["bullets"][s["index"]].strip():
                sugg.append({"section_id": ctx["section"]["id"], "item_id": it["id"], "index": s["index"],
                             "original": it["bullets"][s["index"]], "text": s["text"], "rationale": s["rationale"],
                             "flags": guard.check(s["text"], src)})
        return {"suggestions": sugg, "ask_user": out["ask_user"]}
    if action == "tailor":
        r = ctx["resume"]
        by_id = {it["id"]: (s, it) for s in r.content.get("sections", []) for it in s.get("items", [])}
        sugg, seen = [], set()
        for s in out["suggestions"]:
            hit = by_id.get(s["item_id"])
            if not hit or (s["item_id"], s["index"]) in seen:
                continue
            sec, it = hit
            if s["index"] >= len(it["bullets"]) or s["text"].strip() == it["bullets"][s["index"]].strip():
                continue
            seen.add((s["item_id"], s["index"]))
            flags = guard.check(s["text"], _item_source(it))
            claimed = [t for t in ctx["do_not_claim"] if re.search(rf"(?<!\w){re.escape(t)}(?!\w)", s["text"], re.I)
                       and not re.search(rf"(?<!\w){re.escape(t)}(?!\w)", _item_source(it), re.I)]
            if claimed:
                flags.append("Claims a requirement your profile doesn't support: " + ", ".join(claimed[:4]))
            sugg.append({"section_id": sec["id"], "item_id": it["id"], "item_label": f"{it['title']} · {it['subtitle']}",
                         "index": s["index"], "original": it["bullets"][s["index"]], "text": s["text"],
                         "requirement": s["requirement"], "rationale": s["rationale"], "flags": flags})
        return {"suggestions": sugg, "ask_user": out["ask_user"]}
    if action == "cover_letter":
        c = ctx["letter"]
        paras = c.content.get("paragraphs", [])
        src = "\n".join(paras) + "\n" + "\n".join(s["text"] for s in (c.sources or [])) + "\n" + corpus + \
            "\n" + c.title + " " + c.content.get("recipient", {}).get("company", "")
        sugg = []
        for p in out["paragraphs"]:
            if p["index"] < len(paras) and p["text"].strip() != paras[p["index"]].strip():
                flags = guard.check(p["text"], guard.without_placeholders(src))
                missing = [x for x in guard._PLACEHOLDER.findall(paras[p["index"]]) if x not in p["text"]]
                if missing and not any("placeholder" in f for f in flags):
                    flags.append("Removes a placeholder you still need to fill: " + missing[0][:60])
                sugg.append({"index": p["index"], "original": paras[p["index"]], "text": p["text"],
                             "rationale": p["rationale"], "flags": flags})
        return {"suggestions": sugg, "ask_user": out["ask_user"]}
    if action == "gap_bullet":
        # The draft goes into the user's answer, so anything the profile can't back up is dropped, not flagged.
        from app.modules.jobmatch.answers import MAX_DETAIL, styled

        kept, removed, reasons = [], 0, []
        for s in out["suggestions"][:3]:
            text = re.sub(r"\s+", " ", s["text"]).strip()
            flags = guard.check(text, ctx["source"]) if text and len(text) <= MAX_DETAIL else \
                [f"Longer than {MAX_DETAIL} characters"]
            if flags:
                removed += 1
                reasons += [f for f in flags if f not in reasons]
                continue
            kept.append({"text": styled(text, ctx["siblings"]), "rationale": s["rationale"]})
        return {"requirement": ctx["requirement"], "target": ctx["label"], "suggestions": kept, "removed": removed,
                "removed_reasons": reasons, "ask_user": out["ask_user"]}
    return out  # country, interview: advisory only


# ---------------------------------------------------------------- apply (user-approved)
def _require_confirmation(problems: list[dict], confirm: bool) -> None:
    if problems and not confirm:
        raise AppError("Some changes include details that aren't in your Career DNA. Confirm they are true "
                       "before saving.", code="unconfirmed_facts", status_code=422, details={"changes": problems})


def apply_to_resume(db: Session, user: User, resume_id: uuid.UUID, body: dict) -> dict:
    r = resumes.get_owned(db, user.id, resume_id)
    if body["lock_version"] != r.lock_version:
        raise Conflict("This resume changed since the suggestions were made. Reload and try again.",
                       code="edit_conflict")
    content = copy.deepcopy(r.content)
    corpus = guard.profile_corpus(full_profile(db, user.id))
    problems, applied = [], 0
    for i, ch in enumerate(body["changes"]):
        sec = _section(content, ch["section_id"])
        new = ch["text"].strip()
        if ch.get("item_id"):
            it = _item(sec, ch["item_id"])
            idx = ch.get("index", -1)
            if not (0 <= idx < len(it["bullets"])) or it["bullets"][idx].strip() != ch["original"].strip():
                raise Conflict("The text changed since the suggestion was made. Run the suggestion again.",
                               code="ai_content_changed")
            flags = guard.check(new, _item_source(it))
            it["bullets"][idx] = new[:600]
        else:
            if sec["type"] != "summary" or (sec.get("text", "").strip() != ch["original"].strip()):
                raise Conflict("The text changed since the suggestion was made. Run the suggestion again.",
                               code="ai_content_changed")
            flags = guard.check(new, ch["original"] + "\n" + corpus)
            sec["text"] = new[:3000]
        if flags:
            problems.append({"change": i, "flags": flags})
        applied += 1
    _require_confirmation(problems, body.get("confirm_flagged", False))
    if not applied:
        raise AppError("Select at least one suggestion to apply.", code="nothing_to_apply")
    from app.modules.resumes.schemas import ResumeContent
    r.content = ResumeContent.model_validate(content).model_dump()
    r.lock_version += 1
    action = body.get("action", "ai")
    resumes._snapshot(db, r, "ai", f"Applied {applied} AI suggestion{'s' if applied > 1 else ''} ({action})",
                      source_ref=action)
    record_audit(db, "ai.suggestions_applied", actor_id=user.id, entity_type="resume", entity_id=r.id,
                 meta={"action": action, "changes": applied, "confirmed_flags": len(problems)})
    db.commit()
    db.refresh(r)
    return resumes.resume_out(r)


def apply_to_letter(db: Session, user: User, letter_id: uuid.UUID, body: dict) -> dict:
    c = letters.get_owned(db, user.id, letter_id)
    if body["lock_version"] != c.lock_version:
        raise Conflict("This cover letter changed since the suggestions were made. Reload and try again.",
                       code="edit_conflict")
    content = copy.deepcopy(c.content)
    paras = content.get("paragraphs", [])
    src = "\n".join(paras) + "\n" + "\n".join(s["text"] for s in (c.sources or [])) + "\n" + \
        guard.profile_corpus(full_profile(db, user.id)) + "\n" + c.title + " " + \
        content.get("recipient", {}).get("company", "")
    problems, applied = [], 0
    for i, ch in enumerate(body["changes"]):
        idx = ch.get("index", -1)
        if not (0 <= idx < len(paras)) or paras[idx].strip() != ch["original"].strip():
            raise Conflict("The text changed since the suggestion was made. Run the suggestion again.",
                           code="ai_content_changed")
        new = ch["text"].strip()
        flags = guard.check(new, guard.without_placeholders(src))
        missing = [x for x in guard._PLACEHOLDER.findall(paras[idx]) if x not in new]
        if missing and not any("placeholder" in f for f in flags):
            flags.append("Removes a placeholder you still need to fill: " + missing[0][:60])
        if flags:
            problems.append({"change": i, "flags": flags})
        paras[idx] = new[:3000]
        applied += 1
    _require_confirmation(problems, body.get("confirm_flagged", False))
    if not applied:
        raise AppError("Select at least one suggestion to apply.", code="nothing_to_apply")
    from app.modules.coverletters.schemas import CoverLetterContent
    c.content = CoverLetterContent.model_validate(content).model_dump()
    c.lock_version += 1
    record_audit(db, "ai.suggestions_applied", actor_id=user.id, entity_type="cover_letter", entity_id=c.id,
                 meta={"action": "cover_letter", "changes": applied, "confirmed_flags": len(problems)})
    db.commit()
    db.refresh(c)
    return letters.letter_out(c)


# ---------------------------------------------------------------- admin usage
def usage_summary(db: Session) -> dict:
    rows = db.execute(select(AIUsage.action, AIUsage.status, func.count(), func.sum(AIUsage.input_tokens),
                             func.sum(AIUsage.output_tokens))
                      .where(AIUsage.created_at >= _today_start())
                      .group_by(AIUsage.action, AIUsage.status)).all()
    return {"today": [{"action": a, "status": s, "requests": n, "input_tokens": i or 0, "output_tokens": o or 0}
                      for a, s, n, i, o in rows],
            "total_today": _used_today(db)}
