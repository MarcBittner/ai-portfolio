"""LLM router with usage accounting.

Order in ``auto``: local Ollama, then paid (Anthropic / OpenAI), then OpenRouter free
models (a 404 or 429 moves to the next slug), then a deterministic offline engine.
A call never raises: the offline engine is terminal.
"""

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from llmtrace.text import (
    content_tokens,
    estimate_tokens,
    sentences,
    tokens,
)

LLM_MODE = os.environ.get("LLM_MODE", "auto").lower()
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-haiku-4-5-20251001")
OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.1:8b")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY")
OPENROUTER_FREE_MODELS = [
    m.strip() for m in os.environ.get(
        "OPENROUTER_FREE_MODELS",
        "nvidia/nemotron-3.5-lightning:free,"
        "nvidia/nemotron-3-ultra-550b-a55b:free,"
        "google/gemma-4-26b-a4b-it:free",
    ).split(",") if m.strip()
]
LLM_TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "45"))

OFFLINE_MODEL = "offline-extractive-v1"
PROVIDERS = ("ollama", "anthropic", "openai", "openrouter", "offline")

# Simulated latency of the offline engine, so waterfalls and p95 are deterministic.
SIM_BASE_MS, SIM_PER_IN_TOKEN_MS, SIM_PER_OUT_TOKEN_MS = 40.0, 0.05, 0.8


@dataclass
class LLMResult:
    text: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    finish_reason: str
    latency_ms: float
    latency_source: str
    fallbacks: list[str] = field(default_factory=list)


def _post(url: str, payload: dict, headers: dict | None = None,
          timeout: float = LLM_TIMEOUT) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"content-type": "application/json", **(headers or {})}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - fixed hosts
        return json.loads(resp.read().decode())


def _finish(reason: str | None) -> str:
    return {"end_turn": "stop", "max_tokens": "length", "stop_sequence": "stop",
            "tool_use": "tool_calls"}.get(reason or "", reason or "stop")


def _ollama(system: str, prompt: str, model: str, max_tokens: int) -> dict:
    d = _post(f"{OLLAMA_BASE_URL}/api/chat", {
        "model": model, "stream": False, "options": {"num_predict": max_tokens},
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": prompt}]})
    return {"text": d["message"]["content"], "in": d.get("prompt_eval_count"),
            "out": d.get("eval_count"), "finish": _finish(d.get("done_reason"))}


def _anthropic(system: str, prompt: str, model: str, max_tokens: int) -> dict:
    d = _post("https://api.anthropic.com/v1/messages", {
        "model": model, "max_tokens": max_tokens, "system": system,
        "messages": [{"role": "user", "content": prompt}]},
        headers={"x-api-key": ANTHROPIC_API_KEY or "", "anthropic-version": "2023-06-01"})
    u = d.get("usage") or {}
    return {"text": d["content"][0]["text"], "in": u.get("input_tokens"),
            "out": u.get("output_tokens"), "finish": _finish(d.get("stop_reason"))}


def _openai_compatible(base: str, key: str, model: str, system: str, prompt: str,
                       max_tokens: int) -> dict:
    d = _post(f"{base}/chat/completions", {
        "model": model, "max_tokens": max_tokens,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": prompt}]},
        headers={"authorization": f"Bearer {key}"})
    u = d.get("usage") or {}
    ch = d["choices"][0]
    return {"text": ch["message"]["content"], "in": u.get("prompt_tokens"),
            "out": u.get("completion_tokens"), "finish": _finish(ch.get("finish_reason"))}


def _sentence_budget(prompt: str) -> int:
    m = re.search(r"at most (one|two|three|\d+) sentence", prompt, re.I)
    if not m:
        return 1
    w = m.group(1).lower()
    return {"one": 1, "two": 2, "three": 3}.get(w) or int(w)


def _offline(system: str, prompt: str, max_tokens: int) -> dict:
    """Extractive and deterministic. Honors three cues in the prompt: a sentence budget
    ("at most N sentences"), "figures" (prefer sentences with numbers), and a
    "Question:" line (rank sentences by overlap with it; otherwise by word frequency)."""
    kw = re.search(r"^Keywords:\s*(.*)$", prompt, re.M)
    if kw:
        out = " ".join(dict.fromkeys(content_tokens(kw.group(1))))
        return _clip(out, max_tokens)
    q = re.search(r"^Question:\s*(.*)$", prompt, re.M)
    body = prompt.split("Context:", 1)[-1] if "Context:" in prompt else (
        prompt.split("Document:", 1)[-1])
    body = re.sub(r"^Question:.*$", "", body, flags=re.M)
    sents = sentences(body)
    if not sents:
        return _clip("no content", max_tokens)
    n = _sentence_budget(prompt)
    figures = "figures" in prompt.lower()
    if q:
        qset = set(content_tokens(q.group(1)))
        score = [len(qset & set(content_tokens(s))) for s in sents]
    else:
        freq: dict[str, int] = {}
        for t in content_tokens(body):
            freq[t] = freq.get(t, 0) + 1
        score = [sum(freq.get(t, 0) for t in set(content_tokens(s)))
                 / (1 + len(tokens(s)) ** 0.5) for s in sents]
    if figures:
        score = [x * (1.5 if re.search(r"\d", s) else 1.0)
                 for x, s in zip(score, sents, strict=True)]
    ranked = sorted(range(len(sents)), key=lambda i: (-score[i], i))[:n]
    return _clip(" ".join(sents[i] for i in sorted(ranked)), max_tokens)


def _clip(text: str, max_tokens: int) -> dict:
    limit = max_tokens * 4
    finish = "stop"
    if len(text) > limit:
        text, finish = text[:limit].rstrip(), "length"
    return {"text": text, "in": None, "out": None, "finish": finish}


def _resolve_order(provider: str | None) -> list[str]:
    if provider and provider not in ("auto", "free", "paid", "offline"):
        return [provider]
    mode = provider if provider in ("free", "paid", "offline") else LLM_MODE
    if mode == "offline":
        return ["offline"]
    if mode == "free":
        return ["openrouter", "offline"]
    paid = (["anthropic"] if ANTHROPIC_API_KEY else []) + (
        ["openai"] if OPENAI_API_KEY else [])
    if mode == "paid":
        return [*paid, "offline"]
    return ["ollama", *paid, *(["openrouter"] if OPENROUTER_API_KEY else []), "offline"]


def _openrouter(system: str, prompt: str, max_tokens: int,
                fallbacks: list[str]) -> tuple[dict, str]:
    last: Exception | None = None
    for slug in OPENROUTER_FREE_MODELS:
        try:
            return _openai_compatible("https://openrouter.ai/api/v1",
                                      OPENROUTER_API_KEY or "", slug, system, prompt,
                                      max_tokens), slug
        except urllib.error.HTTPError as exc:
            fallbacks.append(f"openrouter:{slug}: HTTP {exc.code}")
            last = exc
            if exc.code not in (404, 429):
                break
    raise last or OSError("no openrouter models configured")


def complete(prompt: str, system: str = "You are a precise assistant.",
             provider: str | None = "offline", model: str | None = None,
             max_tokens: int = 256) -> LLMResult:
    fallbacks: list[str] = []
    for p in _resolve_order(provider):
        t0 = time.perf_counter()
        used = model
        try:
            if p == "ollama":
                used = model or OLLAMA_MODEL
                raw = _ollama(system, prompt, used, max_tokens)
            elif p == "anthropic" and ANTHROPIC_API_KEY:
                used = model or ANTHROPIC_MODEL
                raw = _anthropic(system, prompt, used, max_tokens)
            elif p == "openai" and OPENAI_API_KEY:
                used = model or OPENAI_MODEL
                raw = _openai_compatible("https://api.openai.com/v1", OPENAI_API_KEY,
                                         used, system, prompt, max_tokens)
            elif p == "openrouter" and OPENROUTER_API_KEY:
                raw, used = _openrouter(system, prompt, max_tokens, fallbacks)
            elif p == "offline":
                raw, used = _offline(system, prompt, max_tokens), OFFLINE_MODEL
            else:
                continue
        except (urllib.error.URLError, OSError, KeyError, IndexError, ValueError,
                TimeoutError) as exc:
            fallbacks.append(f"{p}: {type(exc).__name__}")
            continue
        in_t = raw["in"] if raw["in"] is not None else estimate_tokens(system + prompt)
        out_t = raw["out"] if raw["out"] is not None else estimate_tokens(raw["text"])
        if p == "offline":
            lat = SIM_BASE_MS + SIM_PER_IN_TOKEN_MS * in_t + SIM_PER_OUT_TOKEN_MS * out_t
            src = "simulated"
        else:
            lat, src = (time.perf_counter() - t0) * 1000, "measured"
        return LLMResult(raw["text"], p, used or OFFLINE_MODEL, in_t, out_t,
                         raw["finish"], round(lat, 3), src, fallbacks)
    raw = _offline(system, prompt, max_tokens)
    in_t, out_t = estimate_tokens(system + prompt), estimate_tokens(raw["text"])
    return LLMResult(raw["text"], "offline", OFFLINE_MODEL, in_t, out_t, raw["finish"],
                     round(SIM_BASE_MS + SIM_PER_IN_TOKEN_MS * in_t
                           + SIM_PER_OUT_TOKEN_MS * out_t, 3), "simulated", fallbacks)


def reachable(timeout: float = 1.0) -> bool:
    try:
        with urllib.request.urlopen(  # noqa: S310 - fixed host
            f"{OLLAMA_BASE_URL}/api/tags", timeout=timeout) as resp:
            return resp.status == 200
    except (urllib.error.URLError, OSError, TimeoutError, ValueError):
        return False


def providers_status() -> dict:
    return {
        "mode": LLM_MODE,
        "default_order": _resolve_order("auto"),
        "available": {
            "ollama": reachable(),
            "anthropic": bool(ANTHROPIC_API_KEY),
            "openai": bool(OPENAI_API_KEY),
            "openrouter": bool(OPENROUTER_API_KEY),
            "offline": True,
        },
        "models": {"ollama": OLLAMA_MODEL, "anthropic": ANTHROPIC_MODEL,
                   "openai": OPENAI_MODEL, "openrouter": OPENROUTER_FREE_MODELS,
                   "offline": OFFLINE_MODEL},
    }


