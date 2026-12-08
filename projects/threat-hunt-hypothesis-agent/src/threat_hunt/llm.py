"""Shared-gateway client. Code decides; the model only narrates or picks a template id."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

SYSTEM = ("You are a senior threat hunter writing for a SOC lead. Plain prose, at most 50 words, "
          "no markdown. Use only the facts given. Do not invent hosts, users or counts.")


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 120) -> dict | None:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return None
    body = json.dumps({"messages": [{"role": "system", "content": system},
                                    {"role": "user", "content": prompt}],
                       "max_tokens": max_tokens}).encode()
    req = urllib.request.Request(base + "/v1/chat/completions", data=body,
                                 headers={"content-type": "application/json", "x-visitor-id": visitor})
    try:
        with urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", "90"))) as r:
            d = json.loads(r.read())
        return {"text": d["choices"][0]["message"]["content"].strip(),
                "tier": d.get("x_tier", "unknown"), "label": d.get("x_label", "")}
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError):
        return None


def pick_hunt(hypothesis: str, hunts: dict):
    menu = "; ".join(f"{h.id}={h.title}" for h in hunts.values())
    r = chat("Answer with one id only, or NONE.",
             f"Which hunt tests this hypothesis? {menu}. Hypothesis: {hypothesis[:300]}", max_tokens=6)
    if r:
        for hid in hunts:
            if hid in r["text"].upper():
                return hunts[hid]
    return None


def template_report(hunt, findings, dismissed) -> str:
    if not findings:
        return f"No finding survived review for '{hunt.title}'. {len(dismissed)} candidate(s) were dismissed as benign."
    top = findings[0]
    return (f"The hunt for '{hunt.title}' ({hunt.technique}) produced {len(findings)} finding(s); "
            f"the strongest is {top['entity']}: {top['reason']}. "
            f"{dismissed_note(dismissed)} Confirm the top finding, then promote it to a detection.").replace("  ", " ")


ENTITY = re.compile(r"\b(?:(?:WS|SRV|DC)-[A-Z0-9]+|(?:\d{1,3}\.){3}\d{1,3}|[a-z0-9-]+\.(?:xyz|top|net|com))\b", re.I)


REPORT_TOKENS = 60


def report_prompt(hunt, findings) -> str:
    facts = "; ".join(f"{f['entity']} ({f['severity']}): {f['reason']}" for f in findings[:3])
    return f"Hunt: {hunt.title} ({hunt.technique}). Findings: {facts}. In two sentences say what was found and the next step."


def dismissed_note(dismissed) -> str:
    if not dismissed:
        return ""
    return "Dismissed as benign: " + "; ".join(f"{d['entity']} ({d['dismissed']})" for d in dismissed[:3]) + "."


def report(hunt, findings, dismissed, visitor: str = "") -> dict:
    """Model writes about the findings only; code appends the dismissals and rejects invented entities."""
    note = dismissed_note(dismissed)
    fallback = {"text": template_report(hunt, findings, dismissed), "tier": "offline", "note": "",
                "label": "Deterministic template (no model answered)", "model_used": False}
    if not findings:
        return fallback
    r = chat(SYSTEM, report_prompt(hunt, findings), visitor, REPORT_TOKENS)
    if not r or len(r["text"]) < 30:
        return fallback
    allowed = {f["entity"].lower() for f in findings}
    named = {m.lower() for m in ENTITY.findall(r["text"])}
    if named - allowed:
        return fallback | {"label": "Model answer rejected (named an entity that is not a finding); template shown"}
    return {**r, "note": note, "model_used": True}
