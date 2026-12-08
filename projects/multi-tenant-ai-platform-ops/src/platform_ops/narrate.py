"""Plain-language narration of a finished investigation through the shared gateway.

The model never decides anything: it gets the verdict and the evidence ids and may only
rephrase them. Output is rejected if it cites ids that are not in the investigation."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

SYSTEM = ("You are an on-call assistant. Write exactly two short sentences explaining the "
          "incident for an engineer. Use only the facts given. Do not invent numbers.")
ID_RE = re.compile(r"\b(?:[ltdax]\d+|m:[a-z0-9_]+)\b")


def offline_text(result: dict) -> str:
    if result["root_cause"] == "inconclusive":
        return "No hypothesis had enough evidence. A human should look at the failing traces first."
    act = result["action"]["summary"] if result["action"] else "No action is needed."
    return (f"Most likely cause: {result['root_cause_label'].lower()} "
            f"(evidence {', '.join(result['evidence'][:4])}). {act}")


def _prompt(result: dict) -> str:
    facts = "; ".join(f"{c['text']}" for h in result["hypotheses"][:1]
                      for c in h["checks"] if c["passed"])
    act = result["action"]["summary"] if result["action"] else "no action needed"
    return (f"Cause: {result['root_cause_label']}. Facts: {facts}. "
            f"Evidence ids: {', '.join(result['evidence'][:4])}. Proposed: {act}.")


def narrate(result: dict, visitor: str = "") -> dict:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    off = {"text": offline_text(result), "tier": "offline", "label": "deterministic template",
           "model": "none"}
    if not base or result["root_cause"] == "inconclusive":
        return off
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": SYSTEM},
                                      {"role": "user", "content": _prompt(result)}],
                         "max_tokens": 60}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    d = None
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=55) as r:
                d = json.loads(r.read())
            break
        except urllib.error.HTTPError as e:
            body = e.read()
            if e.code == 429 and b'"limit"' not in body and attempt == 0:
                time.sleep(min(int(e.headers.get("retry-after", "5") or 5), 10))
                continue
            label = "gateway limit reached" if e.code == 429 else f"gateway error {e.code}"
            return {**off, "label": f"{label}; deterministic template shown"}
        except Exception:
            return {**off, "label": "gateway unreachable; deterministic template shown"}
    text = d["choices"][0]["message"]["content"].strip()
    tier = d.get("x_tier", "unknown")
    if tier == "offline":
        return {**off, "label": "gateway had no model available; deterministic template shown"}
    allowed = set(result["evidence"]) | {r["id"] for r in result["runbooks"]}
    if len(text) < 20 or any(i not in allowed for i in ID_RE.findall(text)):
        return {**off, "label": "model answer rejected by the checker; deterministic template shown"}
    names = {"cache": "cached answer", "free": "free hosted model",
             "fallback": d.get("x_label") or "small CPU model"}
    return {"text": text, "tier": tier, "label": names.get(tier, tier),
            "model": d.get("model", "")}
