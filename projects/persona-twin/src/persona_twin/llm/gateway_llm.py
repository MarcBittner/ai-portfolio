"""Shared free-LLM gateway provider (cache -> free models -> small CPU model).

Enabled by LLM_GATEWAY_URL. The gateway's own offline tier is treated as a
failure so the router falls through to the project's mock. The tier that
answered is carried in the response model string so the UI labels it honestly.
"""

import asyncio
import json
import os
import re
import time
import urllib.request

from persona_twin.llm.base import LLMRequest, LLMResponse, LLMUsage, ModelSpec

TIMEOUT_S = float(os.environ.get("LLM_TIMEOUT", "45"))
# The gateway's last tier is a small CPU model (~25 prompt tok/s, ~5 tok/s out) with a
# 40 s budget, so the prompt is compacted to fit it.
MAX_TOKENS = int(os.environ.get("GATEWAY_MAX_TOKENS", "90"))
SYSTEM_CHARS = int(os.environ.get("GATEWAY_SYSTEM_CHARS", "350"))
CONTEXT_CHARS = int(os.environ.get("GATEWAY_CONTEXT_CHARS", "800"))
LINE_CHARS = 400
_CHUNK = re.compile(r"^\[([^\]\s]+)\] ", re.M)
_REFUSAL = ("don't cover", "do not cover", "not cover", "no notes")


def _compact(request: LLMRequest) -> tuple[str, str, list[str]]:
    system = request.system[:SYSTEM_CHARS].rsplit(" ", 1)[0]
    system += (
        "\nSpeak in first person, in character, in two or three sentences, using only "
        "the context. If the context does not answer, say your notes don't cover it."
    )
    context, sep, question = request.user.partition("\n\nQuestion:")
    if not sep:
        return system, request.user[: CONTEXT_CHARS * 2], []
    lines, used, ids = [], 0, []
    for line in context.removeprefix("Context:").strip().splitlines():
        if used >= CONTEXT_CHARS:
            break
        room = CONTEXT_CHARS - used
        lines.append(line[: min(room, LINE_CHARS)])
        used += min(len(line), LINE_CHARS)
        m = _CHUNK.match(line)
        if m:
            ids.append(m.group(1))
    return system, "Context:\n" + "\n".join(lines) + "\n\nQuestion:" + question, ids


def _wrap_structured(text: str, ids: list[str], user: str) -> str:
    """Small CPU models cannot be trusted with strict JSON: take their prose and
    build the answer/citation object around it, citing retrieved chunks the prose draws on."""
    low = text.lower()
    words = {w for w in re.findall(r"[a-z]{5,}", low)}
    cited = []
    for cid in ids:
        m = re.search(r"^\[" + re.escape(cid) + r"\] (.*)$", user, re.M)
        body = set(re.findall(r"[a-z]{5,}", (m.group(1) if m else "").lower()))
        if len(words & body) >= 3:
            cited.append(cid)
    answered = not any(r in low for r in _REFUSAL)
    if answered and not cited and ids:
        cited = ids[:1]
    return json.dumps(
        {"answer": text.strip(), "answered": answered, "citations": cited if answered else []}
    )


class GatewayProvider:
    name = "gateway"
    last_model = ""

    def __init__(self, base_url: str) -> None:
        self._url = base_url.rstrip("/") + "/v1/chat/completions"

    def _post(self, system: str, user: str, max_tokens: int) -> dict:
        req = urllib.request.Request(
            self._url,
            data=json.dumps(
                {
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    "max_tokens": max_tokens,
                }
            ).encode(),
            headers={
                "content-type": "application/json",
                "x-visitor-id": os.environ.get("LLM_VISITOR_ID", ""),
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:  # noqa: S310 - operator-set URL
            return json.loads(resp.read().decode())

    async def complete(self, request: LLMRequest, spec: ModelSpec) -> LLMResponse:
        started = time.perf_counter()
        system, user, ids = _compact(request)
        data = await asyncio.to_thread(
            self._post, system, user, min(request.max_tokens, MAX_TOKENS)
        )
        latency_ms = (time.perf_counter() - started) * 1000
        tier = data.get("x_tier", "unknown")
        if tier == "offline":
            raise RuntimeError("gateway answered from its offline tier")
        label = f" ({data['x_label']})" if tier == "fallback" and data.get("x_label") else ""
        self.last_model = f"{tier}: {data.get('model', '')}{label}"
        usage = data.get("usage") or {}
        text = data["choices"][0]["message"]["content"] or ""
        props = (request.json_schema or {}).get("properties", {})
        if request.json_schema is not None and {"answer", "citations"} <= set(props):
            text = _wrap_structured(text, ids, user)
        return LLMResponse(
            text=text,
            provider=self.name,
            model=f"{tier}: {data.get('model', '')}{label}",
            usage=LLMUsage(
                input_tokens=usage.get("prompt_tokens", 0),
                output_tokens=usage.get("completion_tokens", 0),
            ),
            latency_ms=round(latency_ms, 1),
            cost_usd=0.0,
        )
