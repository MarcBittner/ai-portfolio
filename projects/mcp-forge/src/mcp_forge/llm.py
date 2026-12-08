"""Tool-calling LLM router, standard-library only.

Order in ``auto``: reachable local Ollama, Anthropic (``tool_use``), OpenRouter
free models (OpenAI-style ``tool_calls``), then the deterministic offline planner.
A call never raises: the chain always ends at the planner, so the demo works with
zero keys. Configuration is read from the environment on every call.

  LLM_MODE=auto|free|paid|offline  OPENROUTER_API_KEY / OPENROUTER_MODEL /
  ANTHROPIC_API_KEY / ANTHROPIC_MODEL  OLLAMA_BASE_URL / OLLAMA_MODEL  LLM_TIMEOUT
"""

import json
import os
import time
import urllib.error
import urllib.request

from mcp_forge import planner
from mcp_forge.models import ToolCall, Turn

PROVIDERS = ("ollama", "anthropic", "openrouter", "offline")
_FREE_FALLBACKS = (
    "nvidia/nemotron-3.5-lightning:free,"
    "nvidia/nemotron-3-ultra-550b-a55b:free,"
    "google/gemma-4-26b-a4b-it:free"
)
_reach: dict[str, tuple[float, bool]] = {}


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name) or default


def _post(url: str, payload: dict, headers: dict | None = None) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), method="POST",
        headers={"content-type": "application/json", **(headers or {})})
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


def _model(provider: str) -> str:
    return {
        "ollama": _env("OLLAMA_MODEL", "llama3.1:8b"),
        "anthropic": _env("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001"),
        "openrouter": _env("OPENROUTER_MODEL", "nvidia/nemotron-3.5-lightning:free"),
        "offline": "rule-planner",
    }[provider]


def resolve_order(provider: str | None = "auto") -> list[str]:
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


def _openai_messages(system: str, messages: list[dict]) -> list[dict]:
    out: list[dict] = [{"role": "system", "content": system}]
    for m in messages:
        if m["role"] == "user":
            out.append({"role": "user", "content": m["content"]})
        elif m["role"] == "assistant":
            msg: dict = {"role": "assistant", "content": m.get("text") or None}
            if m.get("tool_calls"):
                msg["tool_calls"] = [
                    {"id": c.id, "type": "function",
                     "function": {"name": c.name, "arguments": json.dumps(c.args)}}
                    for c in m["tool_calls"]]
            out.append(msg)
        else:
            out.append({"role": "tool", "tool_call_id": m["id"], "content": m["content"]})
    return out


def _openai_turn(base: str, key: str | None, model: str, system: str,
                 messages: list[dict], tools: list[dict], provider: str,
                 models: list[str] | None = None) -> Turn:
    payload: dict = {
        "model": model, "messages": _openai_messages(system, messages),
        "max_tokens": 1024,
    }
    if tools:
        payload["tools"] = [
            {"type": "function", "function": {
                "name": t["name"], "description": t["description"],
                "parameters": t["input_schema"]}} for t in tools]
        payload["tool_choice"] = "auto"
    if models:
        payload["models"] = models
    headers = {"authorization": f"Bearer {key}"} if key else {}
    data = _post(f"{base}/chat/completions", payload, headers)
    msg = data["choices"][0]["message"]
    calls = [
        ToolCall(c["id"], c["function"]["name"],
                 json.loads(c["function"].get("arguments") or "{}"))
        for c in msg.get("tool_calls") or []]
    usage = data.get("usage") or {}
    return Turn(
        text=msg.get("content") or "", tool_calls=calls, provider=provider,
        model=data.get("model", model), tokens_in=usage.get("prompt_tokens", 0),
        tokens_out=usage.get("completion_tokens", 0))


def _anthropic_messages(messages: list[dict]) -> list[dict]:
    out: list[dict] = []
    for m in messages:
        if m["role"] == "user":
            out.append({"role": "user", "content": m["content"]})
        elif m["role"] == "assistant":
            blocks: list[dict] = []
            if m.get("text"):
                blocks.append({"type": "text", "text": m["text"]})
            blocks += [{"type": "tool_use", "id": c.id, "name": c.name, "input": c.args}
                       for c in m.get("tool_calls") or []]
            out.append({"role": "assistant", "content": blocks})
        else:
            block = {"type": "tool_result", "tool_use_id": m["id"],
                     "content": m["content"]}
            prev = out[-1] if out else None
            if prev and prev["role"] == "user" and isinstance(prev["content"], list):
                prev["content"].append(block)
            else:
                out.append({"role": "user", "content": [block]})
    return out


def _anthropic_turn(model: str, system: str, messages: list[dict],
                    tools: list[dict]) -> Turn:
    payload: dict = {
        "model": model, "max_tokens": 1024, "system": system,
        "messages": _anthropic_messages(messages),
    }
    if tools:
        payload["tools"] = [
            {"name": t["name"], "description": t["description"],
             "input_schema": t["input_schema"]} for t in tools]
    data = _post("https://api.anthropic.com/v1/messages", payload, {
        "x-api-key": _env("ANTHROPIC_API_KEY"), "anthropic-version": "2023-06-01"})
    blocks = data.get("content") or []
    usage = data.get("usage") or {}
    return Turn(
        text="".join(b["text"] for b in blocks if b.get("type") == "text"),
        tool_calls=[ToolCall(b["id"], b["name"], b.get("input") or {})
                    for b in blocks if b.get("type") == "tool_use"],
        provider="anthropic", model=data.get("model", model),
        tokens_in=usage.get("input_tokens", 0), tokens_out=usage.get("output_tokens", 0))


def chat_tools(system: str, messages: list[dict], tools: list[dict], task: str,
               provider: str | None = "auto") -> Turn:
    """One agent turn: the model either answers or requests native tool calls."""
    fallbacks: list[str] = []
    for p in resolve_order(provider):
        started = time.monotonic()
        try:
            if p == "ollama":
                turn = _openai_turn(f"{_ollama_url()}/v1", None, _model(p), system,
                                    messages, tools, p)
            elif p == "anthropic" and _env("ANTHROPIC_API_KEY"):
                turn = _anthropic_turn(_model(p), system, messages, tools)
            elif p == "openrouter" and _env("OPENROUTER_API_KEY"):
                model = _model(p)
                models = ([m.strip() for m in _env(
                    "OPENROUTER_FREE_FALLBACKS", _FREE_FALLBACKS).split(",")
                    if m.strip()][:3] if model.endswith(":free") else None)
                turn = _openai_turn("https://openrouter.ai/api/v1",
                                    _env("OPENROUTER_API_KEY"), model, system,
                                    messages, tools, p, models)
            elif p == "offline":
                turn = planner.next_turn(task, messages, [t["name"] for t in tools])
            else:
                continue
        except (urllib.error.URLError, OSError, KeyError, IndexError, ValueError,
                TimeoutError, TypeError) as exc:
            fallbacks.append(f"{p}: {type(exc).__name__}")
            continue
        turn.latency_ms = int((time.monotonic() - started) * 1000)
        turn.fallbacks = fallbacks
        return turn
    raise RuntimeError("unreachable: the offline planner always answers")


def providers_status() -> dict:
    has_or, has_an = bool(_env("OPENROUTER_API_KEY")), bool(_env("ANTHROPIC_API_KEY"))
    order = resolve_order("auto")
    return {
        "mode": _env("LLM_MODE", "auto").lower(),
        "active": order[0],
        "order": order,
        "available": {
            "ollama": ollama_reachable(), "anthropic": has_an,
            "openrouter": has_or, "offline": True,
        },
        "models": {p: _model(p) for p in PROVIDERS},
    }
