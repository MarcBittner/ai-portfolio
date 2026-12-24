"""Asks a language model at an OpenAI-compatible address to word the note. The page checks the text before showing it."""
import asyncio
import os
from typing import Annotated

import httpx
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Figure = Annotated[str, StringConstraints(pattern=r"^\d{1,3}\.\d%$")]
Date = Annotated[str, StringConstraints(pattern=r"^\d{1,2} [A-Z][a-z]{2,8} \d{4}$")]
Period = Annotated[str, StringConstraints(max_length=60, pattern=r"^[\w ]+$")]
Line = Annotated[str, StringConstraints(min_length=1, max_length=400, pattern=r"^[^\r\n]+$")]

SYSTEM = (
    "You write a short, plain email from an AI supplier's application specialist to the radiology lead and PACS manager "
    "of an NHS trust. Use only the facts given. Copy every number and date exactly as written, in digits, and add none. "
    "Give the measured use first, then list every request with its owner and date, then the estimate. "
    "Do not promise anything. Do not mention accuracy, diagnosis, patient benefit or time saved unless a fact says so. "
    "British English, under 150 words, no subject line, no names, no placeholders."
)
# A free model answers slowly; more than a few waiting requests would only hold connections open.
# Seconds for the whole answer. The client's own limit counts each read alone, so a slow trickle would never end.
PATIENCE = 40
slots = asyncio.Semaphore(4)


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    owner: Line
    ask: Line
    by: Date


class Facts(BaseModel):
    model_config = ConfigDict(extra="forbid")
    used: Figure
    usedCount: int = Field(ge=0)
    eligible: int = Field(ge=1)
    target: Figure
    period: Period
    review: Date
    reaches: bool
    projected: Figure
    firstPass: Date | None
    sooner: Figure | None
    soonerPeriod: Period | None
    asks: list[Ask] = Field(max_length=10)


def prompt(f: Facts) -> str:
    lines = [
        f"Period: {f.period}",
        f"Measured use: AI result opened before the report was signed: {f.usedCount} of {f.eligible} X-rays ({f.used})",
        f"Agreed level: {f.target}",
        f"Contract review: {f.review}",
        f"Estimate for the review if the requests land on time: {f.projected}, "
        + ("at or above the agreed level" if f.reaches else "below the agreed level"),
    ]
    if f.firstPass:
        lines.append(f"Suggest moving the review to: {f.firstPass}")
    if f.sooner:
        lines.append(f"Over the whole log, {f.soonerPeriod}, within the same referral source, studies flagged urgent were reported {f.sooner} sooner")
    lines += [f"Request: {a.ask}. Owner: {a.owner}. By {a.by}" for a in f.asks]
    return "\n".join(lines) + ("" if f.asks else "\nNo requests: nothing further is needed from the trust")


async def write(facts: Facts, transport: httpx.AsyncBaseTransport | None = None) -> dict:
    """The model's text, or None with the reason. An absent model is a normal answer here, not an error."""
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return {"text": None, "source": None, "reason": "No language model is connected"}
    if slots.locked():
        return {"text": None, "source": None, "reason": "The language model is busy"}
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt(facts)}],
            "max_tokens": 400, "temperature": 0.2}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    try:
        async with asyncio.timeout(PATIENCE), slots, httpx.AsyncClient(timeout=PATIENCE, transport=transport) as client:
            r = await client.post(base.removesuffix("/v1") + "/v1/chat/completions", json=body,
                                  headers={"user-agent": "radiology-ai-usage-review"})
            r.raise_for_status()
            d = r.json()
            text = d["choices"][0]["message"]["content"].strip()
        if d.get("x_tier") == "offline" or not text:
            raise ValueError
    except (httpx.HTTPError, httpx.InvalidURL, TimeoutError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        return {"text": None, "source": None, "reason": "The language model did not answer"}
    return {"text": text[:3000], "source": d.get("x_label") or d.get("model") or "language model", "reason": None}
