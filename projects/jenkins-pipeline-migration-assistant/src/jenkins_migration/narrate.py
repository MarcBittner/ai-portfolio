"""Asks the model which open item the customer engineer should resolve first. The answer counts only if it names a real item."""

import json
import re

from jenkins_migration import model

SYSTEM = ("You help a deployment engineer migrate a customer's Jenkins pipeline. You get open items, each with an id. Pick the one to resolve first and say why in under 20 words. "
          'Answer with one JSON object only, for example {"first":"SEC-CURL-PIPE-SH@Prepare","why":"it runs unverified code on every build"}.')


def candidates(result: dict) -> list[dict]:
    items = [{"key": f"{f['id']}@{f['where']}", "severity": f["severity"], "text": f["text"]} for f in result["findings"] if f["id"] != "SEC-NO-SCAN" or result.get("scans_added")]
    items += [{"key": f"{m['id']}@{m['where']}", "severity": "blocker", "text": m["text"]} for m in result["manual"]]
    rank = {"high": 0, "blocker": 1, "medium": 2, "low": 3}
    return sorted(items, key=lambda x: rank[x["severity"]])


def first_item(result: dict, visitor: str = "") -> dict:
    cs = candidates(result)
    if not cs:
        return {"source": "code", "note": "nothing open: no manual items and no security findings"}
    default = cs[0]["key"]
    keys = {c["key"] for c in cs}
    out = model.chat(SYSTEM, "Open items:\n" + "\n".join(f"- {c['key']} ({c['severity']}): {c['text'][:100]}" for c in cs[:6]), 60, visitor)
    if out is None:
        return {"source": "code", "first": default, "note": "no gateway configured: security findings first, then blockers in file order"}
    if "error" in out:
        return {"source": "code", "first": default, "note": f"model call failed ({out['error']}): security findings first, then blockers in file order"}
    base = {"tier": out["tier"], "label": out.get("label", ""), "model": out.get("model", ""), "raw": out["text"][:300]}
    m = re.search(r"\{.*?\}", out["text"], re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except ValueError:
        d = {}
    if d.get("first") in keys:
        return {**base, "source": "model, item checked", "first": d["first"], "why": str(d.get("why", ""))[:160]}
    return {**base, "source": "code", "first": default, "note": "model answer did not name a real open item: security findings first, then blockers in file order"}
