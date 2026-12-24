"""One model job, through a shared gateway: a client update worded from facts code computed. Rejected drafts are replaced by a template."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

SYSTEM = ("You write a three sentence delivery update for a health plan's chief information officer in plain words. "
          "Use only the facts given. Keep every date as written. Add no numbers, promises or names that are not in the facts.")
TIMEOUT = 45
PROMISES = re.compile(r"\b(guarantee\w*|promise\w*|certainly|compliant|certified)\b", re.I)


def numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


DATES = re.compile(r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}")


def check(text: str, facts: str) -> str:
    """Why a draft is refused, or an empty string."""
    if not text:
        return "empty draft"
    if len(text) > 900:
        return "draft too long"
    extra = numbers(text) - numbers(facts)
    if extra:
        return f"number not in the facts: {', '.join(sorted(extra))}"
    dates = set(DATES.findall(text)) - set(DATES.findall(facts))
    if dates:
        return f"date not in the facts: {', '.join(sorted(dates))}"
    found = PROMISES.search(text)
    return f"makes a promise or compliance claim: {found.group(0)}" if found else ""


def _chat(prompt: str, visitor: str) -> tuple[str, str]:
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not url:
        raise RuntimeError("no model configured")
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": 160}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
            body = json.loads(resp.read())
        text = body["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError) as exc:
        raise RuntimeError("model unreachable or busy") from exc
    if str(body.get("x_tier", "")) == "offline":
        raise RuntimeError("model offline")
    return text, str(body.get("x_label", "")) or "model"


def update(facts: str, visitor: str = "") -> dict:
    try:
        text, label = _chat(f"Facts:\n{facts}", visitor)
    except RuntimeError as exc:
        return {"by": "template", "note": f"{exc}: the facts are shown as written", "text": facts}
    refused = check(text, facts)
    if refused:
        return {"by": "template", "note": f"{label} draft refused ({refused}): the facts are shown as written", "text": facts}
    return {"by": label, "note": "draft passed the number and promise checks; a person still sends it", "text": text}
