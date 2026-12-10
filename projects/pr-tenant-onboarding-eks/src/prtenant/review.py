"""The pull request comment. Facts come from the checks; a model may write only the short summary."""

from __future__ import annotations

from . import llm

SYSTEM = ("You are a platform engineer reviewing a tenant onboarding pull request. In two plain sentences tell the "
          "requester whether it can merge and what to change. Use only the facts given. Do not add numbers.")


def facts(t: dict, result: dict) -> str:
    failed = [c for c in result["policies"] if not c["ok"]]
    if result["mergeable"]:
        return f"Tenant {t['name']}. All policy checks and isolation probes passed. It can merge."
    lines = "; ".join(f"{c['title']} failed ({c['detail']}). Fix: {c['fix']}" for c in failed)
    return f"Tenant {t['name']}. It cannot merge. {lines or 'An isolation probe failed.'}"


def write(t: dict, result: dict, visitor: str = "") -> dict:
    told = facts(t, result)
    reply, tier, label = llm.chat(SYSTEM, told[:900], 110, visitor)
    if reply:
        low = reply.lower()
        says_no = any(w in low for w in ("cannot", "can't", "not merge", "not be merged", "blocked", "not ready"))
        if not llm.grounded(reply, told) or says_no == result["mergeable"]:
            reply, tier, label = "", "offline", "model text disagreed with the checks: template used"
    if not reply:
        failed = [c for c in result["policies"] if not c["ok"]]
        reply = ("Ready to merge. Every policy check and isolation probe passed." if result["mergeable"] else
                 "Cannot merge yet. " + " ".join(c["fix"] for c in failed))
    return {"text": reply, "tier": tier, "label": label}
