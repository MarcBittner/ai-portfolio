"""Shared free LLM gateway client. Offline (no LLM_GATEWAY_URL or a failed call) returns None."""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass
class Reply:
    text: str
    tier: str
    label: str


class LimitReached(Exception):
    def __init__(self, kind: str = "limit"):
        super().__init__(kind)
        self.kind = kind


def enabled() -> bool:
    return bool(os.environ.get("LLM_GATEWAY_URL"))


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 400) -> Reply | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", "45"))) as r:  # noqa: S310
            d = json.loads(r.read())
        if d.get("x_tier") == "offline":
            return None
        return Reply(d["choices"][0]["message"]["content"].strip(), d.get("x_tier", "?"), d.get("x_label", ""))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            try:
                kind = json.loads(e.read()).get("error", {}).get("limit", "limit")
            except (ValueError, OSError):
                kind = "limit"
            raise LimitReached(kind) from e
        return None
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError):
        return None


def limit_label(e: LimitReached) -> str:
    return "offline rules (model busy, try again in a minute)" if e.kind == "busy" else "offline rules (free model limit reached)"


def source_label(reply: Reply | None, used_fallback: bool = False) -> str:
    if used_fallback:
        return "offline rules (model output rejected by validator)"
    if reply is None:
        return "offline rules (no model answered)"
    if reply.tier in ("fallback", "offline"):
        return reply.label or "small fallback model"
    return reply.label or "free hosted model"


NUM = re.compile(r"\d+")
KEYWORDS = {
    "relay_fallback": ("relay", "derp"), "udp_blocked": ("udp",), "acl_deny": ("policy", "acl", "grant", "access"),
    "dns": ("dns", "resolver", "name"), "product_bug": ("bug", "leak", "engineering", "memory"),
}


def narrate(diag: dict, visitor: str = "") -> dict:
    """Customer-facing wording. Kept only if it names the cause and adds no number absent from the facts."""
    facts = f"{diag['label']}. {diag['meaning']} {diag['fix']} {diag.get('detail', '')}"
    offline = {"text": f"{diag['meaning']} {diag['fix']}", "source": source_label(None)}
    if not diag.get("fix"):
        return offline
    try:
        r = chat("You are a calm support engineer. Write at most 2 short plain sentences for a customer. "
                 "Use only the facts given. No new numbers.", facts, visitor, 60)
    except LimitReached as e:
        return offline | {"source": limit_label(e)}
    if r is None:
        return offline
    ok = (any(k in r.text.lower() for k in KEYWORDS.get(diag["cause"], ()))
          and set(NUM.findall(r.text)) <= set(NUM.findall(facts)))
    return {"text": r.text, "source": source_label(r)} if ok else offline | {"source": source_label(r, True)}


def propose_theory(log_lines: list[dict], visitor: str = "") -> dict | None:
    """When the rules are inconclusive: the model may pick a known class and quote one log line. Never used for artefacts."""
    body = "\n".join(ln["line"] for ln in log_lines[:12])
    try:
        r = chat("Reply with exactly two lines. Line 1: one of relay_fallback, udp_blocked, acl_deny, dns, product_bug. "
                 "Line 2: one log line copied exactly.", body, visitor, 50)
    except LimitReached:
        return None
    if r is None:
        return None
    parts = [p.strip() for p in r.text.splitlines() if p.strip()]
    if len(parts) < 2 or parts[0] not in KEYWORDS:
        return None
    quote = next((ln for ln in log_lines if ln["line"] == parts[1] or ln["msg"] == parts[1]), None)
    return {"cause": parts[0], "quote": quote["line"], "n": quote["n"], "source": source_label(r)} if quote else None
