"""The conformance suite: probes an OpenAI-compatible surface and reports per-check evidence."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from .sim import GOLDEN, Spec

FIX_FOR = {
    "chat.id": "id_synth", "chat.usage": "no_usage", "chat.usage_total": "usage_missing_total",
    "chat.finish_reason": "finish_end_turn", "error.shape": "error_flat",
    "stream.sse": "stream_emulation", "stream.done": "no_done", "tools.args_json": "tool_args_object",
    "reasoning.field": "reasoning_field", "cache.usage": "cache_field", "context.limit": "ctx_overstated",
}
FINISH = {"stop", "length", "tool_calls", "content_filter"}
TOOL = {"type": "function", "function": {
    "name": "get_weather", "description": "Current weather for a city",
    "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}}


@dataclass
class Result:
    id: str
    group: str
    title: str
    status: str
    evidence: str
    fix: str | None = None

    def dict(self) -> dict:
        return asdict(self)


def _ok(cid, group, title, ok, evidence, fix=None) -> Result:
    return Result(cid, group, title, "pass" if ok else "fail", evidence, None if ok else fix)


def _skip(cid, group, title, why, status="n/a") -> Result:
    return Result(cid, group, title, status, why)


def _inconclusive(cid, group, title, status, raw) -> Result:
    why = "rate-limited by the shared gateway" if status == 429 else f"no response (HTTP {status})"
    return Result(cid, group, title, "inconclusive", f"{why}: {raw[:80]}")


def _req(model: str, content: str = "Reply with one short word.", **kw) -> dict:
    return {"model": model, "messages": [{"role": "user", "content": content}],
            "max_tokens": 16, **kw}


def run_suite(t, spec: Spec, visitor: str = "") -> list[Result]:
    m = spec.models[0]
    d = spec.declared
    out: list[Result] = []
    status, body, raw = t.chat(_req(m), visitor)
    ms = t.latency("chat")
    if status in (0, 429, 502, 503, 504) and not (body and body.get("choices")):
        for cid, g, title in (("chat.shape", "chat", "Chat completion shape"),
                              ("chat.id", "chat", "Response id/created/object"),
                              ("chat.usage", "usage", "Usage block present"),
                              ("chat.usage_total", "usage", "total_tokens = prompt + completion"),
                              ("chat.finish_reason", "chat", "finish_reason is standard")):
            out.append(_inconclusive(cid, g, title, status, raw or json.dumps(body)))
    else:
        ch = ((body or {}).get("choices") or [{}])[0]
        msg = ch.get("message") or {}
        out.append(_ok("chat.shape", "chat", "Chat completion shape",
                       status == 200 and isinstance(msg.get("content"), str),
                       f"HTTP {status}; choices[0].message.content "
                       f"{'is a string' if isinstance(msg.get('content'), str) else 'missing'}"))
        b = body or {}
        has = [k for k in ("id", "object", "created") if k in b]
        out.append(_ok("chat.id", "chat", "Response id/created/object", len(has) == 3,
                       f"present: {has or 'none'}", FIX_FOR["chat.id"]))
        u = b.get("usage")
        ints = isinstance(u, dict) and all(isinstance(u.get(k), int) for k in
                                            ("prompt_tokens", "completion_tokens"))
        out.append(_ok("chat.usage", "usage", "Usage block present", ints,
                       "usage.prompt_tokens/completion_tokens ints" if ints
                       else "usage missing or malformed", FIX_FOR["chat.usage"]))
        if ints:
            tot_ok = u.get("total_tokens") == u["prompt_tokens"] + u["completion_tokens"]
            out.append(_ok("chat.usage_total", "usage", "total_tokens = prompt + completion",
                           tot_ok, f"total_tokens={u.get('total_tokens')}", FIX_FOR["chat.usage_total"]))
        else:
            out.append(_skip("chat.usage_total", "usage", "total_tokens = prompt + completion",
                             "no usage block to check"))
        fr = ch.get("finish_reason")
        out.append(_ok("chat.finish_reason", "chat", "finish_reason is standard", fr in FINISH,
                       f"finish_reason={fr!r}", FIX_FOR["chat.finish_reason"]))

    s, eb, eraw = t.chat({"model": m, "messages": []}, visitor)
    err = (eb or {}).get("error")
    good = s in (400, 422) and isinstance(err, dict) and isinstance(err.get("message"), str) and "type" in err
    if s in (0, 429):
        out.append(_inconclusive("error.shape", "errors", "Errors use the OpenAI error object", s, eraw))
    else:
        out.append(_ok("error.shape", "errors", "Errors use the OpenAI error object", good,
                       f"HTTP {s}; body keys {sorted((eb or {}).keys())}", FIX_FOR["error.shape"]))

    title = "Streaming is SSE with delta chunks"
    if not d.get("streaming"):
        out += [_skip("stream.sse", "streaming", title, "streaming not declared"),
                _skip("stream.done", "streaming", "Stream ends with [DONE]", "streaming not declared")]
    else:
        s, lines, sbody = t.stream(_req(m), visitor)
        if s in (0, 429):
            out += [_inconclusive("stream.sse", "streaming", title, s, ""),
                    _inconclusive("stream.done", "streaming", "Stream ends with [DONE]", s, "")]
        elif lines is None:
            out += [_ok("stream.sse", "streaming", title, False,
                        "stream:true returned a plain JSON body, not text/event-stream",
                        FIX_FOR["stream.sse"]),
                    _skip("stream.done", "streaming", "Stream ends with [DONE]",
                          "no stream to inspect", "fail")]
            out[-1].fix = FIX_FOR["stream.done"]
        else:
            parsed, bad = [], 0
            for ln in lines:
                if ln == "data: [DONE]":
                    continue
                try:
                    parsed.append(json.loads(ln[6:]))
                except ValueError:
                    bad += 1
            deltas = [c["choices"][0]["delta"].get("content") or "" for c in parsed if c.get("choices")]
            ok = bad == 0 and bool("".join(deltas)) and all(
                c.get("object") == "chat.completion.chunk" for c in parsed)
            out.append(_ok("stream.sse", "streaming", title, ok,
                           f"{len(parsed)} chunks, {bad} unparsable, text={''.join(deltas)[:30]!r}",
                           FIX_FOR["stream.sse"]))
            out.append(_ok("stream.done", "streaming", "Stream ends with [DONE]",
                           lines[-1:] == ["data: [DONE]"], f"last line {lines[-1][:30]!r}",
                           FIX_FOR["stream.done"]))

    if not d.get("tools"):
        out += [_skip("tools.call", "tools", "Model returns a tool call", "tools not declared"),
                _skip("tools.args_json", "tools", "Tool arguments are a JSON string", "tools not declared")]
    else:
        s, tb, traw = t.chat(_req(m, "Weather in Oslo?", tools=[TOOL]), visitor)
        if s in (0, 429):
            out += [_inconclusive("tools.call", "tools", "Model returns a tool call", s, traw),
                    _inconclusive("tools.args_json", "tools", "Tool arguments are a JSON string", s, traw)]
        else:
            msg = ((tb or {}).get("choices") or [{}])[0].get("message") or {}
            calls = msg.get("tool_calls") or []
            out.append(_ok("tools.call", "tools", "Model returns a tool call",
                           bool(calls) and calls[0]["function"]["name"] == "get_weather",
                           f"{len(calls)} tool_calls" if calls else
                           "tools declared but the reply ignored them (plain text)"))
            if calls:
                a = calls[0]["function"].get("arguments")
                ok = False
                if isinstance(a, str):
                    try:
                        ok = "city" in json.loads(a)
                    except ValueError:
                        ok = False
                out.append(_ok("tools.args_json", "tools", "Tool arguments are a JSON string", ok,
                               f"arguments is {type(a).__name__}", FIX_FOR["tools.args_json"]))
            else:
                out.append(_skip("tools.args_json", "tools", "Tool arguments are a JSON string",
                                 "no tool call returned"))

    if not d.get("reasoning"):
        out.append(_skip("reasoning.field", "reasoning", "Reasoning text in `reasoning`",
                         "reasoning not declared"))
    else:
        s, rb, _ = t.chat(_req(m, "Which is larger, 9 or 12?", reasoning={"effort": "low"}), visitor)
        msg = ((rb or {}).get("choices") or [{}])[0].get("message") or {}
        out.append(_ok("reasoning.field", "reasoning", "Reasoning text in `reasoning`",
                       isinstance(msg.get("reasoning"), str),
                       "message.reasoning present" if "reasoning" in msg
                       else f"message keys {sorted(msg)}", FIX_FOR["reasoning.field"]))

    if not d.get("caching"):
        out.append(_skip("cache.usage", "caching", "Cached tokens reported", "caching not declared"))
    else:
        big = _req(m, "word " * 80)
        t.chat(big, visitor)
        _, cb, _ = t.chat(big, visitor)
        u = (cb or {}).get("usage") or {}
        cached = (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
        out.append(_ok("cache.usage", "caching", "Cached tokens reported", cached > 0,
                       f"cached_tokens={cached}" if cached else f"usage keys {sorted(u)}",
                       FIX_FOR["cache.usage"]))

    title = "Enforced context window matches the declared one"
    if t.live:
        out.append(_skip("context.limit", "limits", title,
                         "not probed on a live target (each probe would spend visitor quota)"))
    else:
        found = probe_context(t, m, spec.ctx_declared)
        out.append(_ok("context.limit", "limits", title, found >= spec.ctx_declared * 0.98,
                       f"declared {spec.ctx_declared}, enforced {found}", FIX_FOR["context.limit"]))

    out.append(Result("perf.latency", "performance", "Latency measured", "pass",
                      f"chat round trip {ms} ms ({'live' if t.live else 'simulated'})"))
    return out


def probe_context(t, model: str, declared: int) -> int:
    def accepts(n: int) -> bool:
        s, b, _ = t.chat(_req(model, "w " * n), "")
        return s == 200

    if accepts(declared - 1):
        return declared
    lo, hi = 0, declared
    while hi - lo > max(8, declared // 2000):
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if accepts(mid) else (lo, mid)
    return lo


def benchmark(t, model: str) -> tuple[float, list[dict]]:
    right, misses = 0, []
    for g in GOLDEN:
        s, b, _ = t.chat(_req(model, g["prompt"]), "")
        text = (((b or {}).get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        if s == 200 and text.strip().lower() == g["expect"].lower():
            right += 1
        else:
            misses.append({"prompt": g["prompt"], "expect": g["expect"], "got": text.strip()[:40]})
    return round(right / len(GOLDEN), 3), misses
