"""Simulated inference providers.

Each provider speaks an OpenAI-shaped wire format with the quirks real providers have
(tool arguments as an object, no [DONE] sentinel, different reasoning/cache field names,
overstated context windows...). Everything is deterministic: same spec + request, same bytes.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

QUIRKS = {
    "tool_args_object": "tool_calls[].function.arguments is a JSON object, not a string",
    "no_done": "stream ends without the data: [DONE] sentinel",
    "reasoning_field": "reasoning text returned as reasoning_content instead of reasoning",
    "finish_end_turn": "finish_reason uses end_turn / tool_use instead of stop / tool_calls",
    "usage_missing_total": "usage has no total_tokens",
    "no_usage": "usage block missing entirely",
    "error_flat": "errors are {\"message\": ...} with no type or code",
    "ctx_overstated": "enforced context window is smaller than the declared one",
    "cache_field": "cached prompt tokens reported as usage.cache_read_input_tokens",
    "tools_ignored": "declares tool calling but answers in plain text",
}
FLAGS = ("streaming", "tools", "reasoning", "caching")


class SpecError(ValueError):
    pass


@dataclass
class Spec:
    name: str
    models: list[str]
    ctx_declared: int
    ctx_actual: int
    price_in: float
    price_out: float
    latency_ms: float
    quality: float
    declared: dict[str, bool] = field(default_factory=dict)
    quirks: list[str] = field(default_factory=list)
    zdr: bool = False
    embargo: list[str] = field(default_factory=list)

    def public(self) -> dict:
        return {
            "name": self.name, "models": self.models, "ctx_declared": self.ctx_declared,
            "ctx_actual": self.ctx_actual, "price_in": self.price_in, "price_out": self.price_out,
            "latency_ms": self.latency_ms, "quality": self.quality, "declared": self.declared,
            "quirks": self.quirks, "zdr": self.zdr, "embargo": self.embargo,
        }


def parse_spec(raw: str | dict) -> Spec:
    try:
        d = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError as e:
        raise SpecError(f"spec is not valid JSON: {e}") from e
    if not isinstance(d, dict):
        raise SpecError("spec must be a JSON object")

    def num(key: str, lo: float, hi: float) -> float:
        v = d.get(key)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            raise SpecError(f"{key} must be a number in [{lo}, {hi}]")
        return float(v)

    name = d.get("name")
    if not isinstance(name, str) or not name.replace("-", "").replace("_", "").isalnum() \
            or len(name) > 32:
        raise SpecError("name must be 1-32 chars of letters, digits, - or _")
    models = d.get("models")
    if not isinstance(models, list) or not models or not all(
            isinstance(m, str) and 0 < len(m) <= 64 for m in models):
        raise SpecError("models must be a non-empty list of model slugs")
    quirks = d.get("quirks", [])
    unknown = [q for q in quirks if q not in QUIRKS] if isinstance(quirks, list) else ["?"]
    if unknown:
        raise SpecError(f"unknown quirks {unknown}; known: {sorted(QUIRKS)}")
    declared = d.get("declared", {})
    if not isinstance(declared, dict) or set(declared) - set(FLAGS):
        raise SpecError(f"declared keys must be a subset of {list(FLAGS)}")
    embargo = d.get("embargo", [])
    if not isinstance(embargo, list) or not set(embargo) <= set(models):
        raise SpecError("embargo must be a list of slugs taken from models")
    ctx_declared = int(num("ctx_declared", 512, 2_000_000))
    ctx_actual = int(num("ctx_actual", 256, 2_000_000)) if "ctx_actual" in d else ctx_declared
    return Spec(
        name=name, models=models, ctx_declared=ctx_declared, ctx_actual=ctx_actual,
        price_in=num("price_in", 0, 1000), price_out=num("price_out", 0, 1000),
        latency_ms=num("latency_ms", 1, 60_000), quality=num("quality", 0, 1),
        declared={f: bool(declared.get(f, False)) for f in FLAGS}, quirks=list(quirks),
        zdr=bool(d.get("zdr", False)), embargo=embargo,
    )


def _golden() -> list[dict]:
    out = []
    for i in range(20):
        x, y = 12 + i * 7, 3 + i * 4
        sym, val = [("+", x + y), ("*", x * y), ("-", x - y)][i % 3]
        out.append({"prompt": f"What is {x} {sym} {y}? Reply with the number only.",
                    "expect": str(val), "wrong": str(val + 1), "difficulty": round(0.04 + i * 0.049, 3)})
    return out


GOLDEN = _golden()
GOLDEN_BY_PROMPT = {g["prompt"]: g for g in GOLDEN}
DEGRADE_PENALTY = 0.3


def words(text: str) -> int:
    return len(text.split())


def request_tokens(req: dict) -> int:
    n = sum(words(str(m.get("content") or "")) for m in req.get("messages", []) if isinstance(m, dict))
    return n + (20 if req.get("tools") else 0)


def _h(*parts: object) -> str:
    return hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()


def _err(spec: Spec, status: int, message: str, etype: str, code: str | None = None):
    if "error_flat" in spec.quirks:
        return status, {"message": message}
    body = {"message": message, "type": etype}
    if code:
        body["code"] = code
    return status, {"error": body}


def effective_quality(spec: Spec, fault: str) -> float:
    return spec.quality - (DEGRADE_PENALTY if fault == "degraded" else 0.0)


def latency_ms(spec: Spec, fault: str, key: str = "") -> float:
    jitter = 0.92 + (int(_h(spec.name, key)[:4], 16) / 0xFFFF) * 0.16
    return round(spec.latency_ms * jitter * (3.0 if fault == "degraded" else 1.0), 1)


def _answer(spec: Spec, req: dict, fault: str) -> str:
    last = next((m for m in reversed(req["messages"]) if m.get("role") == "user"), {})
    prompt = str(last.get("content") or "")
    g = GOLDEN_BY_PROMPT.get(prompt)
    if g:
        return g["expect"] if effective_quality(spec, fault) >= g["difficulty"] else g["wrong"]
    return "Summary: " + " ".join(prompt.split()[:14]) + ("..." if words(prompt) > 14 else "")


class SimProvider:
    def __init__(self, spec: Spec):
        self.spec = spec
        self.fault = "none"
        self._seen_prefix: set[str] = set()

    def _precheck(self, req: dict):
        s = self.spec
        if self.fault == "outage":
            return _err(s, 503, "upstream capacity unavailable", "server_error")
        msgs = req.get("messages")
        if not isinstance(msgs, list) or not msgs:
            return _err(s, 400, "messages must be a non-empty array", "invalid_request_error")
        if req.get("model") not in s.models:
            return _err(s, 404, f"model {req.get('model')!r} not served", "invalid_request_error",
                        "model_not_found")
        if request_tokens(req) > s.ctx_actual:
            return _err(s, 400, f"maximum context length is {s.ctx_actual} tokens",
                        "invalid_request_error", "context_length_exceeded")
        return None

    def chat(self, req: dict) -> tuple[int, dict]:
        bad = self._precheck(req)
        if bad:
            return bad
        s = self.spec
        in_tok = request_tokens(req)
        msg: dict = {"role": "assistant", "content": _answer(s, req, self.fault)}
        finish = "stop"
        if req.get("tools") and s.declared.get("tools") and "tools_ignored" not in s.quirks:
            fn = req["tools"][0]["function"]
            args = {k: "Oslo" for k in (fn.get("parameters", {}).get("required") or [])}
            msg = {"role": "assistant", "content": None, "tool_calls": [{
                "id": "call_" + _h(s.name, fn["name"])[:8], "type": "function",
                "function": {"name": fn["name"],
                             "arguments": args if "tool_args_object" in s.quirks else json.dumps(args)},
            }]}
            finish = "tool_calls"
        if req.get("reasoning") and s.declared.get("reasoning"):
            msg["reasoning_content" if "reasoning_field" in s.quirks else "reasoning"] = \
                "Compare the options, check constraints, pick the consistent one."
        if "finish_end_turn" in s.quirks:
            finish = {"stop": "end_turn", "tool_calls": "tool_use"}[finish]
        out_tok = max(1, words(str(msg.get("content") or json.dumps(msg.get("tool_calls")))))
        body: dict = {
            "id": "chatcmpl-" + _h(s.name, json.dumps(req, sort_keys=True))[:12],
            "object": "chat.completion", "created": 1_765_000_000, "model": req["model"],
            "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
        }
        if "no_usage" not in s.quirks:
            usage = {"prompt_tokens": in_tok, "completion_tokens": out_tok,
                     "total_tokens": in_tok + out_tok}
            if "usage_missing_total" in s.quirks:
                del usage["total_tokens"]
            if s.declared.get("caching"):
                prefix = _h(s.name, str(req["messages"][0].get("content")))
                cached = in_tok - 1 if prefix in self._seen_prefix and in_tok > 40 else 0
                self._seen_prefix.add(prefix)
                if "cache_field" in s.quirks:
                    usage["cache_read_input_tokens"] = cached
                else:
                    usage["prompt_tokens_details"] = {"cached_tokens": cached}
            body["usage"] = usage
        return 200, body

    def stream(self, req: dict) -> tuple[int, list[str] | dict]:
        status, body = self.chat({**req, "tools": None})
        if status != 200:
            return status, body
        text = body["choices"][0]["message"]["content"] or ""
        cid, model = body["id"], body["model"]

        def chunk(delta: dict, finish: str | None = None) -> str:
            c = {"id": cid, "object": "chat.completion.chunk", "model": model,
                 "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}
            return "data: " + json.dumps(c)

        parts = text.split(" ")
        lines = [chunk({"role": "assistant", "content": ""})]
        lines += [chunk({"content": p + (" " if i < len(parts) - 1 else "")}) for i, p in enumerate(parts)]
        lines.append(chunk({}, "end_turn" if "finish_end_turn" in self.spec.quirks else "stop"))
        if "no_done" not in self.spec.quirks:
            lines.append("data: [DONE]")
        return 200, lines
