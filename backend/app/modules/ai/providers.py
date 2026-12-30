"""Provider adapters. Every AI call goes through the backend; keys never reach the browser.

Two adapters cover most setups:
- ``openai_compatible``: any Chat Completions API — OpenAI, OpenRouter, Groq, Together, Mistral, DeepSeek,
  and self-hosted servers such as Ollama, LM Studio, vLLM or llama.cpp.
- ``anthropic``: the Anthropic Messages API.
"""
from __future__ import annotations

import ipaddress
import json
import re
import socket
import time
from dataclasses import dataclass, field
from urllib.parse import urlparse

import httpx

from app.modules.ai.prompts import extract_json

KINDS = ("openai_compatible", "anthropic")

# ---------------------------------------------------------------- reasoning / thinking
# Per-provider setting for reasoning models (Claude with thinking, OpenAI o-series and GPT-5, DeepSeek-R1, Qwen…).
# "auto" asks for a low level where the endpoint supports it; plain models ignore the setting.
REASONING_LEVELS = ("auto", "off", "low", "medium", "high")
# Thinking tokens count towards the output limit, so the limit is raised to leave room for the answer.
# Only tokens actually used are billed.
_THINKING_ROOM = {"auto": 6000, "off": 2000, "low": 4000, "medium": 10000, "high": 20000}


def normalize_reasoning(value: object) -> str:
    return value if isinstance(value, str) and value in REASONING_LEVELS else "auto"


def output_limit(answer_tokens: int, reasoning: str) -> int:
    return answer_tokens + _THINKING_ROOM[normalize_reasoning(reasoning)]


def schema_instruction(schema: dict) -> str:
    """Appended to the system prompt when an endpoint cannot enforce a JSON schema itself."""
    return ("\n\nReply with one JSON object only, no other text, matching this JSON Schema:\n"
            + json.dumps(schema, separators=(",", ":")))

# Presets only pre-fill the form; every value stays editable.
PRESETS: list[dict] = [
    {"key": "openrouter", "label": "OpenRouter", "kind": "openai_compatible", "base_url": "https://openrouter.ai/api/v1",
     "model_hint": "vendor/model-name as shown on OpenRouter, e.g. openai/gpt-4o-mini", "needs_key": True, "local": False, "json_mode": True},
    {"key": "openai", "label": "OpenAI", "kind": "openai_compatible", "base_url": "https://api.openai.com/v1",
     "model_hint": "e.g. gpt-4o-mini", "needs_key": True, "local": False, "json_mode": True},
    {"key": "anthropic", "label": "Anthropic", "kind": "anthropic", "base_url": "https://api.anthropic.com",
     "model_hint": "the model id from your provider console", "needs_key": True, "local": False, "json_mode": False},
    {"key": "groq", "label": "Groq", "kind": "openai_compatible", "base_url": "https://api.groq.com/openai/v1",
     "model_hint": "e.g. llama-3.3-70b-versatile", "needs_key": True, "local": False, "json_mode": True},
    {"key": "together", "label": "Together AI", "kind": "openai_compatible", "base_url": "https://api.together.xyz/v1",
     "model_hint": "e.g. meta-llama/Llama-3.3-70B-Instruct-Turbo", "needs_key": True, "local": False, "json_mode": True},
    {"key": "mistral", "label": "Mistral", "kind": "openai_compatible", "base_url": "https://api.mistral.ai/v1",
     "model_hint": "e.g. mistral-small-latest", "needs_key": True, "local": False, "json_mode": True},
    {"key": "deepseek", "label": "DeepSeek", "kind": "openai_compatible", "base_url": "https://api.deepseek.com/v1",
     "model_hint": "e.g. deepseek-chat", "needs_key": True, "local": False, "json_mode": True},
    {"key": "ollama", "label": "Ollama (local)", "kind": "openai_compatible", "base_url": "http://localhost:11434/v1",
     "model_hint": "e.g. llama3.1:8b, qwen2.5:7b", "needs_key": False, "local": True, "json_mode": True},
    {"key": "lmstudio", "label": "LM Studio (local)", "kind": "openai_compatible", "base_url": "http://localhost:1234/v1",
     "model_hint": "the model identifier shown in LM Studio", "needs_key": False, "local": True, "json_mode": False},
    {"key": "selfhosted", "label": "vLLM / llama.cpp / other (self-hosted)", "kind": "openai_compatible",
     "base_url": "http://localhost:8001/v1", "model_hint": "the served model name", "needs_key": False, "local": True,
     "json_mode": False},
]


@dataclass
class ProviderConfig:
    ref: str
    label: str
    kind: str
    base_url: str
    model: str
    api_key: str
    timeout_seconds: int = 60
    max_output_tokens: int = 1500
    temperature: float = 0.2
    json_mode: bool = True
    reasoning: str = "auto"


@dataclass
class Completion:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    duration_ms: int = 0
    model: str = ""  # as reported by the provider
    reasoned: bool = False  # the model thought before answering (when detectable)
    reasoning_tokens: int | None = None  # when the provider reports them
    notes: list[str] = field(default_factory=list)  # adjustments made to get an answer


class ProviderError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


# Tests swap this for an httpx.MockTransport.
_transport: httpx.BaseTransport | None = None


def set_transport(t: httpx.BaseTransport | None) -> None:
    global _transport
    _transport = t


# ---------------------------------------------------------------- endpoint validation (SSRF)
_ALWAYS_BLOCKED = [ipaddress.ip_network(n) for n in ("169.254.0.0/16", "fe80::/10", "0.0.0.0/8", "224.0.0.0/4")]


def _is_private(ip) -> bool:
    return ip.is_private or ip.is_loopback or ip.is_reserved or ip.is_unspecified


def validate_base_url(url: str, *, allow_private: bool, resolve: bool = True) -> str:
    """Return a normalized base URL or raise ProviderError.

    Link-local addresses (cloud metadata services) are always refused. Loopback/private addresses are only
    allowed when ``allow_private`` is true (admin-configured providers, or AI_ALLOW_PRIVATE_ENDPOINTS).
    Plain http is only allowed for private/loopback hosts so API keys are not sent in clear text.
    """
    url = (url or "").strip().rstrip("/")
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise ProviderError("invalid_endpoint", "Enter a full http(s) URL, for example https://openrouter.ai/api/v1.")
    if p.username or p.password:
        raise ProviderError("invalid_endpoint", "Don't put credentials in the URL; use the API key field.")
    if p.query or p.fragment:
        raise ProviderError("invalid_endpoint", "The base URL must not contain a query string.")
    if not resolve:
        return url
    try:
        infos = socket.getaddrinfo(p.hostname, p.port or (443 if p.scheme == "https" else 80),
                                   proto=socket.IPPROTO_TCP)
    except (socket.gaierror, UnicodeError):
        raise ProviderError("invalid_endpoint", f"Couldn't resolve {p.hostname}.") from None
    private = False
    for info in infos:
        ip = ipaddress.ip_address(str(info[4][0]).split("%")[0])
        mapped = getattr(ip, "ipv4_mapped", None)
        if mapped is not None:
            ip = mapped
        if any(ip in n for n in _ALWAYS_BLOCKED if n.version == ip.version):
            raise ProviderError("blocked_endpoint", "That address is not allowed.")
        if _is_private(ip):
            private = True
    if private and not allow_private:
        raise ProviderError("private_endpoint_not_allowed",
                            "Local or private-network endpoints are disabled for personal providers on this "
                            "installation. Ask an administrator to add it as a shared provider.")
    if p.scheme == "http" and not private:
        raise ProviderError("insecure_endpoint", "Use https for providers on the internet.")
    return url


# ---------------------------------------------------------------- adapters
def _client(cfg: ProviderConfig) -> httpx.Client:
    timeout = httpx.Timeout(cfg.timeout_seconds, connect=min(10, cfg.timeout_seconds))
    return httpx.Client(timeout=timeout, follow_redirects=False, transport=_transport)


def _error_detail(resp: httpx.Response) -> str:
    try:
        body = resp.json()
        err = body.get("error") if isinstance(body, dict) else None
        detail = (err.get("message") if isinstance(err, dict) else err) or body.get("message", "") or ""
    except Exception:  # noqa: BLE001
        detail = ""
    return str(detail)[:200]


def _raise_for(resp: httpx.Response) -> None:
    if resp.status_code < 400:
        return
    detail = _error_detail(resp)
    code = resp.status_code
    if code in (401, 403):
        raise ProviderError("ai_auth_failed", "The provider rejected the API key.")
    if code == 404:
        raise ProviderError("ai_model_not_found", "The model or endpoint was not found. Check the base URL and "
                                                  f"the model name. {detail}".strip())
    if code == 429:
        raise ProviderError("ai_provider_busy", "The provider is rate limiting requests. Try again shortly.")
    if code in (400, 422):
        raise ProviderError("ai_bad_request", f"The provider rejected the request. {detail}".strip())
    raise ProviderError("ai_provider_error", f"The provider returned an error ({code}).")


def _cut_short(reasoned: bool) -> ProviderError:
    if reasoned:
        return ProviderError("ai_truncated", "The AI reply was cut short while the model was still thinking. "
                                             "Set Reasoning / thinking to a lower level (or Off) in the provider "
                                             "settings and try again.")
    return ProviderError("ai_truncated", "The AI reply was cut short. Raise “Max output tokens” in the "
                                         "provider settings, or lower the Reasoning level, and try again.")


_REFUSED = "The provider declined this request. You can keep editing manually."
_THINK_TAG = re.compile(r"<(think|thinking|reasoning)>", re.I)
_OPENAI_REASONING_MODEL = re.compile(r"^(o\d|gpt-5)", re.I)


def _is_openrouter(base_url: str) -> bool:
    host = (urlparse(base_url).hostname or "").lower()
    return host == "openrouter.ai" or host.endswith(".openrouter.ai")


def _is_openai_reasoning_model(model: str) -> bool:
    """OpenAI's reasoning families take max_completion_tokens and no temperature (also as "openai/o3" etc.)."""
    return bool(_OPENAI_REASONING_MODEL.match(model.rsplit("/", 1)[-1]))


def _openai_body(cfg: ProviderConfig, system: str, user: str, schema: dict | None, o: dict) -> dict:
    if o["format"] == "none" and schema is not None:
        system += schema_instruction(schema)
    body: dict = {
        "model": cfg.model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        o["token_param"]: o["tokens"],
    }
    if o["temperature"] is not None:
        body["temperature"] = o["temperature"]
    if o["format"] == "json_schema":
        body["response_format"] = {"type": "json_schema",
                                   "json_schema": {"name": "result", "strict": False, "schema": schema}}
    elif o["format"] == "json_object":
        body["response_format"] = {"type": "json_object"}
    if o["effort"] is not None:
        if o["openrouter"]:  # OpenRouter maps its own object to each model's way of controlling thinking
            body["reasoning"] = {"enabled": False} if o["effort"] == "off" else {"effort": o["effort"]}
        else:
            body["reasoning_effort"] = o["effort"]
    return body


def _openai_adjust(o: dict, error: str, answer_tokens: int) -> str | None:
    """Change the request after a 400 and say what changed, or None when nothing is left to try."""
    if o["temperature"] is not None and "temperature" in error:
        o["temperature"] = None
        return "This model does not accept a temperature; it was left out."
    if o["effort"] is not None and "reasoning" in error:
        o["effort"] = None
        return "This model or endpoint does not accept a reasoning level; its default is used."
    if o["token_param"] == "max_tokens" and "max_completion_tokens" in error:
        o["token_param"] = "max_completion_tokens"
        return "This is a reasoning model: the output limit is sent as max_completion_tokens."
    if o["token_param"] == "max_completion_tokens" and "max_completion_tokens" in error and "max_tokens" in error:
        o["token_param"] = "max_tokens"
        return "This endpoint expects max_tokens."
    if o["tokens"] > answer_tokens and any(w in error for w in ("max_tokens", "max_completion_tokens", "maximum",
                                                                  "context length")):
        o["tokens"] = answer_tokens
        return "This model has a smaller output limit; the room left for thinking was reduced."
    if o["format"] == "json_schema":
        o["format"] = "json_object"
        return "This endpoint does not support JSON schemas; JSON mode is used instead."
    if o["format"] == "json_object":
        o["format"] = "none"
        return "This endpoint does not support JSON mode; JSON is requested in the prompt instead."
    return None


def _openai(cfg: ProviderConfig, system: str, user: str, schema: dict | None = None) -> Completion:
    """Chat Completions. Reasoning models and other servers differ in what they accept, so a request the
    endpoint rejects with HTTP 400/422 is repeated without the parameter the error names (temperature, reasoning,
    max_tokens <-> max_completion_tokens, a too-large output limit), then json_schema -> json_object -> prompt."""
    headers = {"Content-Type": "application/json"}
    if cfg.api_key:
        headers["Authorization"] = f"Bearer {cfg.api_key}"
    openrouter = _is_openrouter(cfg.base_url)
    if openrouter:
        headers["X-Title"] = "Roleprint"
    mode = normalize_reasoning(cfg.reasoning)
    reasoning_model = _is_openai_reasoning_model(cfg.model)
    effort: str | None
    if mode in ("low", "medium", "high"):
        effort = mode
    elif reasoning_model or (openrouter and mode == "auto"):
        # "Automatic" asks for little thinking where the endpoint lets us say so: without it some models think
        # for thousands of tokens and run past the timeout before writing the answer.
        effort = "low"
    else:
        effort = "off" if openrouter else None
    o = {
        "token_param": "max_completion_tokens" if reasoning_model else "max_tokens",
        "tokens": output_limit(cfg.max_output_tokens, mode),
        "temperature": None if reasoning_model else cfg.temperature,
        "effort": effort,
        "openrouter": openrouter,
        "format": ("json_schema" if schema else "json_object") if cfg.json_mode else "none",
    }
    notes: list[str] = []
    with _client(cfg) as c:
        for attempt in range(7):
            resp = c.post(f"{cfg.base_url}/chat/completions", headers=headers,
                          json=_openai_body(cfg, system, user, schema, o))
            if resp.status_code in (400, 422) and attempt < 6:
                note = _openai_adjust(o, resp.text.lower(), cfg.max_output_tokens)
                if note:
                    notes.append(note)
                    continue
            break
    _raise_for(resp)
    try:
        data = resp.json()
        choice = data["choices"][0]
        msg = choice.get("message") or {}
        content = msg.get("content") or ""
        if isinstance(content, list):  # some servers return content parts
            content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
    except Exception:  # noqa: BLE001
        raise ProviderError("ai_bad_response", "The provider returned an unexpected response.") from None
    usage = data.get("usage") or {}
    rt = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
    reasoned = bool(msg.get("reasoning_content") or msg.get("reasoning") or (rt or 0) > 0
                    or _THINK_TAG.search(content))
    if extract_json(content) is None:
        if choice.get("finish_reason") == "length":
            raise _cut_short(reasoned)
        if msg.get("refusal"):
            raise ProviderError("ai_refused", _REFUSED)
    return Completion(text=content, input_tokens=int(usage.get("prompt_tokens") or 0),
                      output_tokens=int(usage.get("completion_tokens") or 0),
                      model=str(data.get("model") or cfg.model), reasoned=reasoned,
                      reasoning_tokens=int(rt) if rt is not None else None, notes=notes)


# Each step drops one newer feature that an older or different Claude model may not accept: the one the error
# names, else the first still in use, in this order.
_ANTHROPIC_STEPS = {
    "thinking_off": "This model cannot turn thinking off; the lowest effort is used instead.",
    "effort": "This model does not accept an effort setting; its default is used.",
    "temperature": "This model does not accept a temperature; it was left out.",
}
_ANTHROPIC_HINTS = {"thinking_off": ("thinking", "disabled"), "effort": ("effort", "output_config"),
                    "temperature": ("temperature",)}


def _anthropic_next_step(o: dict, error: str) -> str | None:
    for k, words in _ANTHROPIC_HINTS.items():
        if o[k] and any(w in error for w in words):
            return k
    return next((k for k in _ANTHROPIC_STEPS if o[k]), None)


def _anthropic(cfg: ProviderConfig, system: str, user: str, schema: dict | None = None) -> Completion:
    """Messages API. Works with thinking models and older ones: the output limit leaves room for thinking, and if
    a model rejects a newer parameter (disabled thinking, effort, temperature) the request is repeated without
    it. JSON is requested in the prompt (each task states the expected shape), so ``schema`` is not sent."""
    base = cfg.base_url[:-3] if cfg.base_url.endswith("/v1") else cfg.base_url
    headers = {"Content-Type": "application/json", "x-api-key": cfg.api_key, "anthropic-version": "2023-06-01"}
    mode = normalize_reasoning(cfg.reasoning)
    o: dict = {"thinking_off": mode == "off", "effort": mode if mode in ("low", "medium", "high") else "low",
               "temperature": True}
    notes: list[str] = []
    with _client(cfg) as c:
        while True:
            body: dict = {
                "model": cfg.model,
                "system": system,
                "messages": [{"role": "user", "content": user}],
                "max_tokens": output_limit(cfg.max_output_tokens, mode),
            }
            if o["temperature"]:
                body["temperature"] = cfg.temperature
            if o["thinking_off"]:
                body["thinking"] = {"type": "disabled"}
            if o["effort"]:
                body["output_config"] = {"effort": o["effort"]}  # short rewriting tasks: low keeps latency down
            resp = c.post(f"{base}/v1/messages", headers=headers, json=body)
            step = _anthropic_next_step(o, resp.text.lower()) if resp.status_code == 400 else None
            if step is None:
                break
            o[step] = False
            notes.append(_ANTHROPIC_STEPS[step])
    _raise_for(resp)
    try:
        data = resp.json()
        blocks = data.get("content") or []
        text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
        reasoned = any(b.get("type") in ("thinking", "redacted_thinking") for b in blocks)
    except Exception:  # noqa: BLE001
        raise ProviderError("ai_bad_response", "The provider returned an unexpected response.") from None
    stop = data.get("stop_reason")
    if stop == "refusal":
        raise ProviderError("ai_refused", _REFUSED)
    if stop == "max_tokens" and extract_json(text) is None:
        raise _cut_short(reasoned)
    usage = data.get("usage") or {}
    return Completion(text=text, input_tokens=int(usage.get("input_tokens") or 0),
                      output_tokens=int(usage.get("output_tokens") or 0),
                      model=str(data.get("model") or cfg.model), reasoned=reasoned, notes=notes)


def complete(cfg: ProviderConfig, system: str, user: str, *, schema: dict | None = None) -> Completion:
    """One request to the provider (plus automatic adjusted retries). ``schema`` is the expected JSON Schema:
    OpenAI-compatible endpoints with JSON mode on are asked to follow it, falling back to JSON mode and then to
    the prompt alone."""
    if cfg.kind not in KINDS:
        raise ProviderError("invalid_provider", "Unknown provider type.")
    started = time.monotonic()
    try:
        out = (_anthropic if cfg.kind == "anthropic" else _openai)(cfg, system, user, schema)
    except httpx.ConnectTimeout:
        raise ProviderError("ai_unreachable", "Couldn't connect to the provider in time (network or DNS problem). "
                                              "Check the base URL and that the server is running.") from None
    except httpx.TimeoutException:
        raise ProviderError("ai_timeout",
                            f"The model did not finish within {cfg.timeout_seconds} seconds. It may be thinking "
                            "for a long time: set Reasoning / thinking to Off or Low in the provider settings, "
                            "choose a faster model, or raise the timeout.") from None
    except httpx.TransportError:
        raise ProviderError("ai_unreachable", "Couldn't connect to the provider (network or DNS error). Check the "
                                              "base URL, that the server is running, and that this server can "
                                              "reach it.") from None
    out.duration_ms = int((time.monotonic() - started) * 1000)
    return out
