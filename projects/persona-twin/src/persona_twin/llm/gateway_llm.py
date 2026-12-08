"""Shared free-LLM gateway provider (cache -> free models -> small CPU model).

Enabled by LLM_GATEWAY_URL. The gateway's own offline tier is treated as a
failure so the router falls through to the project's mock. The tier that
answered is carried in the response model string so the UI labels it honestly.
"""

import asyncio
import json
import os
import time
import urllib.request

from persona_twin.llm.base import LLMRequest, LLMResponse, LLMUsage, ModelSpec

TIMEOUT_S = float(os.environ.get("LLM_TIMEOUT", "60"))


class GatewayProvider:
    name = "gateway"

    def __init__(self, base_url: str) -> None:
        self._url = base_url.rstrip("/") + "/v1/chat/completions"

    def _post(self, request: LLMRequest) -> dict:
        system = request.system
        if request.json_schema is not None:
            system += "\nReply with only a JSON object matching this schema: " + json.dumps(
                request.json_schema
            )
        req = urllib.request.Request(
            self._url,
            data=json.dumps(
                {
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": request.user},
                    ],
                    "max_tokens": request.max_tokens,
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
        data = await asyncio.to_thread(self._post, request)
        latency_ms = (time.perf_counter() - started) * 1000
        tier = data.get("x_tier", "unknown")
        if tier == "offline":
            raise RuntimeError("gateway answered from its offline tier")
        label = f" ({data['x_label']})" if tier == "fallback" and data.get("x_label") else ""
        usage = data.get("usage") or {}
        return LLMResponse(
            text=data["choices"][0]["message"]["content"] or "",
            provider=self.name,
            model=f"{tier}: {data.get('model', '')}{label}",
            usage=LLMUsage(
                input_tokens=usage.get("prompt_tokens", 0),
                output_tokens=usage.get("completion_tokens", 0),
            ),
            latency_ms=round(latency_ms, 1),
            cost_usd=0.0,
        )
