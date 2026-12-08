"""Chat router, standard library only.

Order in ``auto``: reachable local Ollama, Anthropic, OpenRouter free models (each slug
tried in turn; a 404 or 429 moves to the next), then the deterministic offline extractor.
A call never raises: the chain always ends offline, so the demo works with zero keys.

  LLM_MODE=auto|free|paid|offline  OPENROUTER_API_KEY / OPENROUTER_MODEL /
  OPENROUTER_FREE_FALLBACKS  ANTHROPIC_API_KEY / ANTHROPIC_MODEL
  OLLAMA_BASE_URL / OLLAMA_MODEL  LLM_TIMEOUT
"""

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from structft import offline

PROVIDERS = ("ollama", "anthropic", "openrouter", "offline")
_FREE_SLUGS = (
    "nvidia/nemotron-3.5-lightning:free,"
    "nvidia/nemotron-3-ultra-550b-a55b:free,"
    "google/gemma-4-26b-a4b-it:free"
)
_PRICE_PER_MTOK = {"anthropic": (1.0, 5.0)}
_reach: dict[str, tuple[float, bool]] = {}


@dataclass
class Request:
    system: str
    messages: list[dict]
    kind: str
    text: str
    prev: dict | None = None
    errors: list[dict] = field(default_factory=list)


@dataclass
class Completion:
    text: str
    provider: str
    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: int = 0
    cost_usd: float = 0.0
    fallbacks: list[str] = field(default_factory=list)


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name) or default


def _post(url: str, payload: dict, headers: dict | None = None) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        method="POST",
        headers={"content-type": "application/json", **(headers or {})},
    )
    timeout = float(_env("LLM_TIMEOUT", "45"))
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        return json.loads(resp.read().decode())


def _ollama_url() -> str:
    return _env("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")


def ollama_reachable() -> bool:
    url = _ollama_url()
    hit = _reach.get(url)
    if hit and time.monotonic() - hit[0] < 30:
        return hit[1]
    try:
        with urllib.request.urlopen(f"{url}/api/tags", timeout=0.4) as resp:  # noqa: S310
            ok = resp.status == 200
    except (urllib.error.URLError, OSError, TimeoutError, ValueError):
        ok = False
    _reach[url] = (time.monotonic(), ok)
    return ok


def free_slugs() -> list[str]:
    first = _env("OPENROUTER_MODEL", "nvidia/nemotron-3.5-lightning:free")
    rest = _env("OPENROUTER_FREE_FALLBACKS", _FREE_SLUGS).split(",")
    seen: list[str] = []
    for s in [first, *rest]:
        s = s.strip()
        if s and s not in seen:
            seen.append(s)
    return seen


def _model(provider: str) -> str:
    return {
        "ollama": _env("OLLAMA_MODEL", "llama3.1:8b"),
        "anthropic": _env("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001"),
        "openrouter": free_slugs()[0],
        "offline": "rule-extractor+fault-sim",
        "gateway": "gateway",
    }[provider]


def _base_order(provider: str | None = "auto") -> list[str]:
    mode = _env("LLM_MODE", "auto").lower()
    if provider in PROVIDERS and provider != "offline":
        return [provider, "offline"]
    if provider in ("free", "paid", "offline"):
        mode = provider
    elif provider not in (None, "auto"):
        return ["offline"]
    if mode == "free":
        return ["openrouter", "offline"]
    if mode == "paid":
        return ["anthropic", "offline"]
    order = ["ollama"] if ollama_reachable() else []
    if mode == "offline":
        return [*order, "offline"]
    if _env("ANTHROPIC_API_KEY"):
        order.append("anthropic")
    if _env("OPENROUTER_API_KEY"):
        order.append("openrouter")
    return [*order, "offline"]


def resolve_order(provider: str | None = "auto") -> list[str]:
    return _with_gateway(_base_order(provider), provider)


def _gateway_chat(system: str, messages: list[dict], max_tokens: int) -> tuple[str, str, dict]:
    """Shared free-LLM gateway (cache -> free models -> small CPU model). The model
    string names the tier that answered so UIs can label it."""
    base = _env("LLM_GATEWAY_URL").rstrip("/")
    data = _post(
        base + "/v1/chat/completions",
        {"messages": [{"role": "system", "content": system}, *messages], "max_tokens": max_tokens},
        {"x-visitor-id": _env("LLM_VISITOR_ID")},
    )
    tier = data.get("x_tier", "unknown")
    if tier == "offline":
        raise ValueError("gateway answered from its offline tier")
    label = f" ({data['x_label']})" if tier == "fallback" and data.get("x_label") else ""
    return (
        data["choices"][0]["message"]["content"] or "",
        f"{tier}: {data.get('model', '')}{label}",
        data.get("usage") or {},
    )


def _with_gateway(order: list[str], provider: str | None) -> list[str]:
    mode = provider if provider in ("free", "paid", "offline") else _env("LLM_MODE", "auto").lower()
    pinned = provider not in (None, "auto", "free", "paid", "offline")
    if (
        not _env("LLM_GATEWAY_URL")
        or pinned
        or mode not in ("auto", "free")
        or "offline" not in order
    ):
        return order
    i = order.index("offline")
    return order[:i] + ["gateway"] + order[i:]


def est_tokens(s: str) -> int:
    return max(1, len(s) // 4)


def _chat_openai(base: str, key: str | None, model: str, req: Request) -> tuple[str, dict]:
    msgs = [{"role": "system", "content": req.system}, *req.messages]
    payload = {"model": model, "messages": msgs, "max_tokens": 1024, "temperature": 0}
    headers = {"authorization": f"Bearer {key}"} if key else {}
    data = _post(f"{base}/chat/completions", payload, headers)
    return data["choices"][0]["message"]["content"] or "", data.get("usage") or {}


def _chat_anthropic(model: str, req: Request) -> tuple[str, dict]:
    data = _post(
        "https://api.anthropic.com/v1/messages",
        {
            "model": model,
            "max_tokens": 1024,
            "system": req.system,
            "messages": req.messages,
            "temperature": 0,
        },
        {"x-api-key": _env("ANTHROPIC_API_KEY"), "anthropic-version": "2023-06-01"},
    )
    text = "".join(b["text"] for b in data.get("content") or [] if b.get("type") == "text")
    u = data.get("usage") or {}
    return text, {
        "prompt_tokens": u.get("input_tokens", 0),
        "completion_tokens": u.get("output_tokens", 0),
    }


def _offline(req: Request) -> tuple[str, dict]:
    obj = (
        offline.repair(req.kind, req.text, req.prev, req.errors)
        if req.prev is not None
        else offline.first_attempt(req.kind, req.text)
    )
    return json.dumps(obj), {}


def complete(req: Request, provider: str | None = "auto") -> Completion:
    fallbacks: list[str] = []
    prompt_chars = len(req.system) + sum(len(m["content"]) for m in req.messages)
    for p in resolve_order(provider):
        started = time.monotonic()
        model = _model(p)
        try:
            if p == "ollama":
                text, usage = _chat_openai(f"{_ollama_url()}/v1", None, model, req)
            elif p == "anthropic" and _env("ANTHROPIC_API_KEY"):
                text, usage = _chat_anthropic(model, req)
            elif p == "openrouter" and _env("OPENROUTER_API_KEY"):
                text, usage = "", {}
                for slug in free_slugs():
                    try:
                        text, usage = _chat_openai(
                            "https://openrouter.ai/api/v1", _env("OPENROUTER_API_KEY"), slug, req
                        )
                        model = slug
                        break
                    except urllib.error.HTTPError as exc:
                        fallbacks.append(f"{slug}: HTTP {exc.code}")
                        if exc.code not in (404, 429):
                            raise
                else:
                    raise OSError("all free models unavailable")
            elif p == "gateway":
                text, model, usage = _gateway_chat(req.system, req.messages, 1024)
            elif p == "offline":
                text, usage = _offline(req)
            else:
                continue
        except (
            urllib.error.URLError,
            OSError,
            KeyError,
            IndexError,
            ValueError,
            TimeoutError,
            TypeError,
        ) as exc:
            fallbacks.append(f"{p}: {type(exc).__name__}")
            continue
        t_in = usage.get("prompt_tokens") or est_tokens("x" * prompt_chars)
        t_out = usage.get("completion_tokens") or est_tokens(text)
        pin, pout = _PRICE_PER_MTOK.get(p, (0.0, 0.0))
        return Completion(
            text=text,
            provider=p,
            model=model,
            tokens_in=t_in,
            tokens_out=t_out,
            latency_ms=int((time.monotonic() - started) * 1000),
            cost_usd=round((t_in * pin + t_out * pout) / 1e6, 6),
            fallbacks=fallbacks,
        )
    raise RuntimeError("unreachable: the offline extractor always answers")


def providers_status() -> dict:
    order = resolve_order("auto")
    return {
        "mode": _env("LLM_MODE", "auto").lower(),
        "active": order[0],
        "order": order,
        "available": {
            "ollama": ollama_reachable(),
            "anthropic": bool(_env("ANTHROPIC_API_KEY")),
            "openrouter": bool(_env("OPENROUTER_API_KEY")),
            "gateway": bool(_env("LLM_GATEWAY_URL")),
            "offline": True,
        },
        "models": {p: _model(p) for p in PROVIDERS},
        "openrouter_free_slugs": free_slugs(),
    }
