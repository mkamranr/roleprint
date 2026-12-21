"""Provider adapters. Every AI call goes through the backend; keys never reach the browser.

Two adapters cover most setups:
- ``openai_compatible``: any Chat Completions API — OpenAI, OpenRouter, Groq, Together, Mistral, DeepSeek,
  and self-hosted servers such as Ollama, LM Studio, vLLM or llama.cpp.
- ``anthropic``: the Anthropic Messages API.
"""
from __future__ import annotations

import ipaddress
import socket
import time
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

KINDS = ("openai_compatible", "anthropic")

# Presets only pre-fill the form; every value stays editable.
PRESETS: list[dict] = [
    {"key": "openrouter", "label": "OpenRouter", "kind": "openai_compatible", "base_url": "https://openrouter.ai/api/v1",
     "model_hint": "e.g. openai/gpt-4o-mini, meta-llama/llama-3.1-70b-instruct", "needs_key": True, "local": False, "json_mode": True},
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


@dataclass
class Completion:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    duration_ms: int = 0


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


def _raise_for(resp: httpx.Response) -> None:
    if resp.status_code < 400:
        return
    detail = ""
    try:
        body = resp.json()
        err = body.get("error") if isinstance(body, dict) else None
        detail = (err.get("message") if isinstance(err, dict) else err) or body.get("message", "") or ""
    except Exception:  # noqa: BLE001
        detail = ""
    detail = str(detail)[:200]
    code = resp.status_code
    if code in (401, 403):
        raise ProviderError("ai_auth_failed", "The provider rejected the API key.")
    if code == 404:
        raise ProviderError("ai_model_not_found",
                            f"The provider couldn't find that model or endpoint. {detail}".strip())
    if code == 429:
        raise ProviderError("ai_provider_busy", "The provider is rate limiting requests. Try again shortly.")
    if code in (400, 422):
        raise ProviderError("ai_bad_request", f"The provider rejected the request. {detail}".strip())
    raise ProviderError("ai_provider_error", f"The provider returned an error ({code}).")


def _openai(cfg: ProviderConfig, system: str, user: str) -> Completion:
    headers = {"Content-Type": "application/json"}
    if cfg.api_key:
        headers["Authorization"] = f"Bearer {cfg.api_key}"
    if "openrouter.ai" in cfg.base_url:
        headers["X-Title"] = "Roleprint"
    body: dict = {
        "model": cfg.model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": cfg.temperature,
        "max_tokens": cfg.max_output_tokens,
    }
    with _client(cfg) as c:
        resp = None
        if cfg.json_mode:
            resp = c.post(f"{cfg.base_url}/chat/completions", headers=headers,
                          json=body | {"response_format": {"type": "json_object"}})
            if resp.status_code in (400, 422):
                resp = None  # Some servers don't support JSON mode; retry once without it.
        if resp is None:
            resp = c.post(f"{cfg.base_url}/chat/completions", headers=headers, json=body)
    _raise_for(resp)
    try:
        data = resp.json()
        text = data["choices"][0]["message"]["content"] or ""
    except Exception:  # noqa: BLE001
        raise ProviderError("ai_bad_response", "The provider returned an unexpected response.") from None
    usage = data.get("usage") or {}
    return Completion(text=text, input_tokens=int(usage.get("prompt_tokens") or 0),
                      output_tokens=int(usage.get("completion_tokens") or 0))


def _anthropic(cfg: ProviderConfig, system: str, user: str) -> Completion:
    base = cfg.base_url[:-3] if cfg.base_url.endswith("/v1") else cfg.base_url
    headers = {"Content-Type": "application/json", "x-api-key": cfg.api_key, "anthropic-version": "2023-06-01"}
    body = {
        "model": cfg.model,
        "system": system,
        "messages": [{"role": "user", "content": user}],
        "max_tokens": cfg.max_output_tokens,
        "temperature": cfg.temperature,
    }
    with _client(cfg) as c:
        resp = c.post(f"{base}/v1/messages", headers=headers, json=body)
    _raise_for(resp)
    try:
        data = resp.json()
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    except Exception:  # noqa: BLE001
        raise ProviderError("ai_bad_response", "The provider returned an unexpected response.") from None
    usage = data.get("usage") or {}
    return Completion(text=text, input_tokens=int(usage.get("input_tokens") or 0),
                      output_tokens=int(usage.get("output_tokens") or 0))


def complete(cfg: ProviderConfig, system: str, user: str) -> Completion:
    if cfg.kind not in KINDS:
        raise ProviderError("invalid_provider", "Unknown provider type.")
    started = time.monotonic()
    try:
        out = (_anthropic if cfg.kind == "anthropic" else _openai)(cfg, system, user)
    except httpx.TimeoutException:
        raise ProviderError("ai_timeout",
                            f"The provider didn't answer within {cfg.timeout_seconds} seconds.") from None
    except httpx.TransportError:
        raise ProviderError("ai_unreachable", "Couldn't connect to the provider. Check the URL and that the "
                                              "server is running.") from None
    out.duration_ms = int((time.monotonic() - started) * 1000)
    return out
