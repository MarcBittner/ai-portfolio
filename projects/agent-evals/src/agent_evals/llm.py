"""LLM router, standard-library only: local Ollama, then paid, then free OpenRouter,
then a deterministic offline terminal that never raises.

  LLM_MODE=auto|free|paid|offline  OLLAMA_BASE_URL / OLLAMA_MODEL
  ANTHROPIC_API_KEY / ANTHROPIC_MODEL  OPENROUTER_API_KEY / OPENROUTER_MODEL
  OPENROUTER_FREE_FALLBACKS  LLM_TIMEOUT
A 404/429 from a free model moves OpenRouter on to the next slug in the list.
Configuration is read from the environment on every call.
"""

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

PROVIDERS = ("ollama", "anthropic", "openrouter", "offline")
_FREE = (
    "nvidia/nemotron-3.5-lightning:free,nvidia/nemotron-3-ultra-550b-a55b:free,"
    "google/gemma-4-26b-a4b-it:free"
)
_reach: dict[str, tuple[float, bool]] = {}


@dataclass
class LLMResult:
    text: str
    provider: str
    model: str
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
    with urllib.request.urlopen(  # noqa: S310 - fixed hosts
        req, timeout=float(_env("LLM_TIMEOUT", "45"))
    ) as resp:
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


def model_for(provider: str) -> str:
    return {
        "ollama": _env("OLLAMA_MODEL", "llama3.1:8b"),
        "anthropic": _env("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001"),
        "openrouter": _env("OPENROUTER_MODEL", "nvidia/nemotron-3.5-lightning:free"),
        "offline": "none",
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
    if mode == "offline":
        return ["offline"]
    if mode == "free":
        return ["openrouter", "offline"] if _env("OPENROUTER_API_KEY") else ["offline"]
    if mode == "paid":
        return ["anthropic", "offline"] if _env("ANTHROPIC_API_KEY") else ["offline"]
    order = ["ollama"] if ollama_reachable() else []
    if _env("ANTHROPIC_API_KEY"):
        order.append("anthropic")
    if _env("OPENROUTER_API_KEY"):
        order.append("openrouter")
    return [*order, "offline"]


def _gateway_chat(
    system: str, messages: list[dict], max_tokens: int
) -> tuple[str, str, dict]:
    """Shared free-LLM gateway (cache -> free models -> small CPU model). The model
    string names the tier that answered so UIs can label it."""
    base = _env("LLM_GATEWAY_URL").rstrip("/")
    data = _post(
        base + "/v1/chat/completions",
        {
            "messages": [{"role": "system", "content": system}, *messages],
            "max_tokens": max_tokens,
        },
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
    mode = (
        provider
        if provider in ("free", "paid", "offline")
        else _env("LLM_MODE", "auto").lower()
    )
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


def resolve_order(provider: str | None = "auto") -> list[str]:
    return _with_gateway(_base_order(provider), provider)


def _chat(
    base: str,
    key: str | None,
    model: str,
    system: str,
    prompt: str,
    models: list[str] | None,
) -> tuple[str, str]:
    payload: dict = {
        "model": model,
        "max_tokens": 600,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
    }
    if models:
        payload["models"] = models
    headers = {"authorization": f"Bearer {key}"} if key else {}
    data = _post(f"{base}/chat/completions", payload, headers)
    return data["choices"][0]["message"]["content"] or "", data.get("model", model)


def complete(prompt: str, system: str, provider: str | None = "auto") -> LLMResult:
    fallbacks: list[str] = []
    for p in resolve_order(provider):
        model = model_for(p)
        try:
            if p == "ollama":
                text, model = _chat(
                    f"{_ollama_url()}/v1", None, model, system, prompt, None
                )
            elif p == "anthropic" and _env("ANTHROPIC_API_KEY"):
                data = _post(
                    "https://api.anthropic.com/v1/messages",
                    {
                        "model": model,
                        "max_tokens": 600,
                        "system": system,
                        "messages": [{"role": "user", "content": prompt}],
                    },
                    {
                        "x-api-key": _env("ANTHROPIC_API_KEY"),
                        "anthropic-version": "2023-06-01",
                    },
                )
                text = "".join(b.get("text", "") for b in data["content"])
            elif p == "openrouter" and _env("OPENROUTER_API_KEY"):
                slugs = [
                    m.strip()
                    for m in _env("OPENROUTER_FREE_FALLBACKS", _FREE).split(",")
                    if m.strip()
                ][:3]
                text, model = _chat(
                    "https://openrouter.ai/api/v1",
                    _env("OPENROUTER_API_KEY"),
                    model,
                    system,
                    prompt,
                    slugs if model.endswith(":free") else None,
                )
            elif p == "gateway":
                text, model, _ = _gateway_chat(
                    system, [{"role": "user", "content": prompt}], 600
                )
            elif p == "offline":
                return LLMResult("", "offline", "none", fallbacks)
            else:
                continue
        except (
            urllib.error.URLError,
            OSError,
            KeyError,
            IndexError,
            ValueError,
            TypeError,
            TimeoutError,
        ) as exc:
            fallbacks.append(f"{p}: {type(exc).__name__}")
            continue
        return LLMResult(text, p, model, fallbacks)
    return LLMResult("", "offline", "none", fallbacks)


def complete_json(
    prompt: str, system: str, provider: str | None = "auto"
) -> tuple[object | None, LLMResult]:
    res = complete(prompt, system, provider)
    raw = res.text.strip()
    if raw.count("```") >= 2:
        raw = raw.split("```")[1].removeprefix("json").strip()
    start, end = raw.find("{"), raw.rfind("}")
    if res.provider == "offline" or start == -1 or end < start:
        return None, res
    try:
        return json.loads(raw[start : end + 1]), res
    except ValueError:
        return None, res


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
        "models": {p: model_for(p) for p in PROVIDERS},
        "free_models": [
            m.strip()
            for m in _env("OPENROUTER_FREE_FALLBACKS", _FREE).split(",")
            if m.strip()
        ][:3],
    }
