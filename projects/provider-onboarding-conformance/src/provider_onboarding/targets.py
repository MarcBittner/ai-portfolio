"""Wire targets (simulated or real HTTP) and the adapter that normalises them."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from .sim import SimProvider, latency_ms, request_tokens, words

Resp = tuple[int, dict | None, str]
StreamResp = tuple[int, list[str] | None, dict | None]


class SimTarget:
    live = False

    def __init__(self, provider: SimProvider):
        self.provider = provider

    @property
    def name(self) -> str:
        return self.provider.spec.name

    def chat(self, req: dict, visitor: str = "") -> Resp:
        status, body = self.provider.chat(req)
        return status, body, ""

    def stream(self, req: dict, visitor: str = "") -> StreamResp:
        status, out = self.provider.stream(req)
        return (status, out, None) if isinstance(out, list) else (status, None, out)

    def latency(self, key: str = "") -> float:
        return latency_ms(self.provider.spec, self.provider.fault, key)


class HttpTarget:
    live = True

    def __init__(self, name: str, base_url: str, timeout: float = 45.0):
        self.name = name
        self.base = base_url.rstrip("/")
        self.timeout = timeout
        self.last_ms = 0.0

    def _post(self, payload: dict, visitor: str) -> tuple[int, str, str]:
        req = urllib.request.Request(
            self.base + "/v1/chat/completions", data=json.dumps(payload).encode(), method="POST",
            headers={"content-type": "application/json", "x-visitor-id": visitor[:80]})
        t0 = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                status, ctype, text = r.status, r.headers.get("content-type", ""), r.read().decode()
        except urllib.error.HTTPError as e:
            status, ctype, text = e.code, e.headers.get("content-type", ""), e.read().decode()
        except (OSError, ValueError) as e:
            status, ctype, text = 0, "", str(e)
        self.last_ms = round((time.monotonic() - t0) * 1000, 1)
        return status, ctype, text

    def chat(self, req: dict, visitor: str = "") -> Resp:
        status, _, text = self._post({k: v for k, v in req.items() if k != "stream"}, visitor)
        try:
            body = json.loads(text)
        except ValueError:
            body = None
        return status, body if isinstance(body, dict) else None, text[:200]

    def stream(self, req: dict, visitor: str = "") -> StreamResp:
        status, ctype, text = self._post({**req, "stream": True}, visitor)
        if status == 200 and "event-stream" in ctype:
            return status, [ln for ln in text.splitlines() if ln.strip()], None
        try:
            body = json.loads(text)
        except ValueError:
            body = None
        return status, None, body if isinstance(body, dict) else None

    def latency(self, key: str = "") -> float:
        return self.last_ms


FIXES = {
    "id_synth": "synthesise id/created/object when the provider omits them",
    "usage_missing_total": "compute total_tokens = prompt + completion",
    "no_usage": "estimate usage from word counts and mark it estimated",
    "finish_end_turn": "map end_turn -> stop, tool_use -> tool_calls",
    "error_flat": "wrap non-standard errors as {error: {message, type, code}}",
    "stream_emulation": "emulate SSE by chunking the completed reply",
    "no_done": "append the data: [DONE] sentinel",
    "tool_args_object": "serialise tool arguments to a JSON string",
    "reasoning_field": "rename reasoning_content to reasoning",
    "cache_field": "move cache_read_input_tokens to prompt_tokens_details.cached_tokens",
    "ctx_overstated": "spec correction: lower the declared context window to the enforced one",
}


@dataclass
class Adapter:
    target: SimTarget | HttpTarget
    fixes: frozenset[str]

    @property
    def name(self) -> str:
        return self.target.name

    @property
    def live(self) -> bool:
        return self.target.live

    def latency(self, key: str = "") -> float:
        return self.target.latency(key)

    def _error(self, status: int, body: dict | None, raw: str) -> dict:
        if "error_flat" not in self.fixes:
            return body or {}
        if body and isinstance(body.get("error"), dict) and "type" in body["error"]:
            return body
        inner = (body or {}).get("error")
        inner = inner if isinstance(inner, dict) else {}
        msg = inner.get("message") or (body or {}).get("message") \
            or json.dumps((body or {}).get("detail", raw))[:200]
        return {"error": {"message": str(msg), "type": "upstream_error",
                          "code": str(inner.get("limit") or status or "network")}}

    def chat(self, req: dict, visitor: str = "") -> Resp:
        status, body, raw = self.target.chat(req, visitor)
        if status != 200 or body is None:
            return status, self._error(status, body, raw) if status else body, raw
        return status, self._normalise(body, req), raw

    def _normalise(self, body: dict, req: dict) -> dict:
        f = self.fixes
        out = json.loads(json.dumps(body))
        if "id_synth" in f:
            out.setdefault("id", "chatcmpl-adapted")
            out.setdefault("object", "chat.completion")
            out.setdefault("created", 0)
        for ch in out.get("choices", []):
            msg = ch.get("message", {})
            if "finish_end_turn" in f:
                ch["finish_reason"] = {"end_turn": "stop", "tool_use": "tool_calls"}.get(
                    ch.get("finish_reason"), ch.get("finish_reason"))
            if "reasoning_field" in f and "reasoning_content" in msg:
                msg["reasoning"] = msg.pop("reasoning_content")
            if "tool_args_object" in f:
                for tc in msg.get("tool_calls") or []:
                    a = tc["function"].get("arguments")
                    if not isinstance(a, str):
                        tc["function"]["arguments"] = json.dumps(a)
        u = out.get("usage")
        if u is None and "no_usage" in f:
            p = request_tokens(req)
            c = sum(words(str(c.get("message", {}).get("content") or "")) for c in out["choices"])
            out["usage"] = {"prompt_tokens": p, "completion_tokens": max(1, c),
                            "total_tokens": p + max(1, c), "estimated": True}
        elif u is not None:
            if "usage_missing_total" in f and "total_tokens" not in u:
                u["total_tokens"] = u["prompt_tokens"] + u["completion_tokens"]
            if "cache_field" in f and "cache_read_input_tokens" in u:
                u["prompt_tokens_details"] = {"cached_tokens": u.pop("cache_read_input_tokens")}
        return out

    def stream(self, req: dict, visitor: str = "") -> StreamResp:
        status, lines, body = self.target.stream(req, visitor)
        if status != 200:
            return status, None, self._error(status, body, "")
        if lines is None:
            if "stream_emulation" not in self.fixes or not body:
                return status, None, body
            text = body["choices"][0]["message"]["content"] or ""
            cid = body.get("id", "chatcmpl-adapted")

            def ck(delta: dict, fin: str | None = None) -> str:
                return "data: " + json.dumps({
                    "id": cid, "object": "chat.completion.chunk", "model": body.get("model", ""),
                    "choices": [{"index": 0, "delta": delta, "finish_reason": fin}]})

            parts = text.split(" ")
            lines = [ck({"role": "assistant", "content": ""})]
            lines += [ck({"content": p + (" " if i < len(parts) - 1 else "")})
                      for i, p in enumerate(parts)]
            lines += [ck({}, "stop"), "data: [DONE]"]
            return status, lines, None
        lines = list(lines)
        if "no_done" in self.fixes and lines[-1:] != ["data: [DONE]"]:
            lines.append("data: [DONE]")
        if "finish_end_turn" in self.fixes:
            lines = [ln.replace('"end_turn"', '"stop"') for ln in lines]
        return status, lines, None


def identity(target: SimTarget | HttpTarget) -> Adapter:
    return Adapter(target, frozenset())
