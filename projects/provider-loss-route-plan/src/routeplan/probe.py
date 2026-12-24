"""One real request to the connected model, recorded as it comes off the wire and read by the same contract check."""
import json
import os
import time

import httpx

from .contract import Recording, Sent, Tool

ASK = "Find flights from OSL to LIS on 2027-02-11. Use the tool."
SCHEMA = {"type": "function", "function": {
    "name": "find_flights", "description": "Search flights",
    "parameters": {"type": "object", "properties": {k: {"type": "string"} for k in ("from", "to", "day")},
                   "required": ["from", "to", "day"]}}}
MAX_CHARS = 60_000


class Unavailable(Exception):
    pass


class DayCap:
    """Model calls left today. In memory, so a restart starts the count again."""

    def __init__(self, limit: int, clock=time.time):
        self.limit, self.clock, self.day, self.used = limit, clock, None, 0

    def take(self) -> bool:
        day = int(self.clock() // 86400)
        if day != self.day:
            self.day, self.used = day, 0
        self.used += 1
        return self.used <= self.limit


def configured() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


async def record() -> Recording:
    body = {"messages": [{"role": "user", "content": ASK}], "tools": [SCHEMA], "stream": True,
            "stream_options": {"include_usage": True}, "max_tokens": 200}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    headers = {"user-agent": "provider-loss-route-plan"}
    if os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/").removesuffix("/v1") + "/v1/chat/completions"
    text, until = "", time.monotonic() + 25
    try:
        async with httpx.AsyncClient(timeout=15) as client, client.stream("POST", url, json=body, headers=headers) as reply:
            reply.raise_for_status()
            async for part in reply.aiter_text():
                text += part
                if len(text) > MAX_CHARS or time.monotonic() > until:
                    break
    except (httpx.HTTPError, httpx.InvalidURL, ValueError) as error:
        raise Unavailable from error
    if not text.strip():
        raise Unavailable
    # The gateway has no tokenizer for an unknown model, so the count is taken as billed and not judged.
    return Recording(sent=Sent(prompt_tokens=_billed(text) or 1, tool=Tool(name="find_flights", required=["from", "to", "day"])),
                     stream=text[:MAX_CHARS])


def _billed(text: str) -> int | None:
    for line in reversed(text.splitlines()):
        try:
            count = json.loads(line.strip().removeprefix("data:"))["usage"]["prompt_tokens"]
            return count if isinstance(count, int) and 0 < count <= 10_000_000 else None
        except (ValueError, KeyError, TypeError, RecursionError):
            continue
    return None
