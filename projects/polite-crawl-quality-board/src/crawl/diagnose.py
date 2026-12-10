"""Name the cause of a failing fetch from its wire trace. A model may propose; the trace has to back it."""

from __future__ import annotations

import json
import re

from .llm import gateway_chat

CAUSES = {
    "dns": ("dns: response NXDOMAIN", "The hostname no longer resolves.",
            "Check the authoritative record and the resolver path; park the host and re-probe on a long interval."),
    "login_expired": ("session_expired", "The session cookie expired and the site redirects to its login page.",
                      "Hand to a person: renew access only if the site's terms allow it. Do not retry."),
    "rate_limited": ("x-block-reason: request rate", "The site blocked this client for requesting too fast.",
                     "Stop, wait out the block, lower the per-host rate, honour Retry-After."),
    "upstream_error": ("503 Service Unavailable", "The server is failing intermittently.",
                       "Retry with jittered backoff and a try limit."),
    "needs_render": ('<div id="root"></div>', "The data is drawn by JavaScript; the HTML is an empty shell.",
                     "Route this host to the rendering pool."),
}


def by_rules(wire: list[str]) -> dict | None:
    for cause, (marker, _, _) in CAUSES.items():
        for line in wire:
            if marker in line:
                return {"cause": cause, "evidence": line}
    return None


def check(text: str, wire: list[str]) -> tuple[dict | None, str]:
    m = re.search(r"\{.*?\}", text, re.S)
    try:
        d = json.loads(m.group(0)) if m else None
        cause, quote = d["cause"], str(d["evidence"]).strip()
    except (ValueError, KeyError, TypeError):
        return None, "the answer was not the requested JSON"
    if cause not in CAUSES:
        return None, f"unknown cause {cause!r}"
    line = next((w for w in wire if quote and quote in w), None)
    if line is None:
        return None, "the quoted evidence is not in the trace"
    if CAUSES[cause][0] not in line:
        return None, f"the quoted line does not show {cause}"
    return {"cause": cause, "evidence": line}, ""


def diagnose(wire: list[str], visitor: str = "") -> dict:
    ruled = by_rules(wire)
    answer = gateway_chat(
        "You diagnose web crawler failures. Reply with JSON only: "
        '{"cause": one of ' + json.dumps(list(CAUSES)) + ', "evidence": one line copied exactly from the trace}',
        "Trace:\n" + "\n".join(wire), visitor=visitor, max_tokens=80)
    model = {"used": False, "note": "no model gateway configured"}
    verdict, source = ruled, "rules"
    if answer:
        if "error" in answer:
            model = {"used": False, "note": answer["error"]}
        else:
            accepted, why = check(answer["text"], wire)
            model = {"used": accepted is not None, "label": answer.get("label"), "tier": answer.get("tier"),
                     "ms": answer["ms"], "note": "answer matches the trace" if accepted else f"rejected: {why}"}
            if accepted:
                verdict, source = accepted, "model, checked against the trace"
    if verdict is None:
        return {"cause": None, "source": source, "model": model, "explain": "No known cause. Needs a person.",
                "action": "Capture packets for this host and inspect.", "evidence": None}
    _, explain, action = CAUSES[verdict["cause"]]
    return {**verdict, "source": source, "model": model, "explain": explain, "action": action}
