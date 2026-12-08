"""Shared free LLM gateway client (stdlib only). Every answer carries the tier that produced it."""

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass


class Unavailable(Exception):
    pass


@dataclass
class Reply:
    text: str
    tier: str
    model: str
    label: str

    def source(self) -> str:
        who = f"{self.tier}: {self.model}" if self.model else self.tier
        return f"{who} ({self.label})" if self.tier == "fallback" and self.label else who


def chat(system: str, prompt: str, max_tokens: int = 120, visitor: str = "") -> Reply:
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not url:
        raise Unavailable("no gateway configured")
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("LLM_TIMEOUT", "45"))) as r:  # noqa: S310
            d = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise Unavailable("rate limited" if e.code == 429 else f"HTTP {e.code}") from e
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise Unavailable(type(e).__name__) from e
    tier = d.get("x_tier", "unknown")
    if tier == "offline":
        raise Unavailable("gateway is on its offline tier")
    try:
        text = d["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as e:
        raise Unavailable("malformed gateway reply") from e
    return Reply(text, tier, d.get("model", ""), d.get("x_label", ""))


CLASSIFY_SYSTEM = (
    "You label steps of a business process. For each numbered step answer exactly one line: "
    "number|kind|short name. kind is user (a person does it), service (software does it with fixed "
    "rules) or agent (an AI model does it with judgement). Short name is at most 5 words. "
    "No other text.\nExample:\n1|user|Customer submits form\n2|service|Validate receipts\n"
    "3|agent|Classify severity"
)


def classify_steps(steps: list[str], visitor: str = ""):
    """Returns ({index: (kind, name or None)}, Reply).

    Lines that do not validate are dropped; a name sharing fewer than two words with its step is discarded.
    """
    prompt = "\n".join(f"{i + 1}. {s}" for i, s in enumerate(steps))
    rep = chat(CLASSIFY_SYSTEM, prompt, max_tokens=14 * len(steps) + 10, visitor=visitor)
    out = {}
    for line in rep.text.splitlines():
        m = re.match(r"^\s*(\d+)[^|]*\|\s*(user|service|agent)\s*(?:\|\s*(.*?)\s*)?$", line, re.I)
        if not (m and 1 <= int(m.group(1)) <= len(steps)):
            continue
        i = int(m.group(1)) - 1
        name = (m.group(3) or "").strip(" .")
        words = {w[:4] for w in re.findall(r"[a-z]+", name.lower())}
        shared = words & {w[:4] for w in re.findall(r"[a-z]+", steps[i].lower())}
        keep = 3 <= len(name) <= 50 and len(shared) >= 2
        out[i] = (m.group(2).lower(), name[:1].upper() + name[1:] if keep else None)
    return out, rep


def narrate(system: str, facts: str, visitor: str = "", max_tokens: int = 110) -> Reply:
    return chat(system, facts, max_tokens=max_tokens, visitor=visitor)
