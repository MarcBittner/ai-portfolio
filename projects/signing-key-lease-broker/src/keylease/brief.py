"""The after-drill note for leadership. Facts come from code; a model may reword them and
its draft is kept only if it states the same facts and claims nothing the drill did not test."""
from __future__ import annotations

import re

from keylease import llm

OVERCLAIM = re.compile(r"\b(no (data|funds|money) (was|were)|fully secure|completely safe|guarantee|no risk|resolved the breach)", re.I)


def facts_note(d: dict) -> str:
    failed = [c["check"] for c in d["checks"] if not c["ok"]]
    verdict = "All checks passed." if d["passed"] else f"Failed: {'; '.join(failed)}."
    return (f"Drill: host {d['service']} was treated as compromised. We cut off {d['leases_revoked']} lease(s) "
            f"and replaced {len(d['keys_rotated'])} key(s): {', '.join(d['keys_rotated']) or 'none'}. "
            f"{verdict} {d['signatures_to_review']} earlier signature(s) from that host still need review.")


def acceptable(text: str, d: dict) -> str | None:
    if d["service"] not in text:
        return "does not name the host"
    if OVERCLAIM.search(text):
        return "claims something the drill did not test"
    if "drill" not in text.lower() and "exercise" not in text.lower():
        return "does not say this was a drill"
    allowed = set(re.findall(r"\d+", facts_note(d)))
    if set(re.findall(r"\d+", text)) - allowed:
        return "contains a number that is not in the facts"
    return None


def write(d: dict, visitor: str = "") -> dict:
    base = facts_note(d)
    r = llm.chat("You write short, plain incident notes for a chief operating officer. Use only the facts given.",
                 f"Rewrite in at most three sentences, keeping the host name and the word drill: {base}",
                 base, visitor, max_tokens=110)
    if r["tier"] == "offline":
        return {"text": base, "tier": "offline", "label": "written by code (no model answered)"}
    why = acceptable(r["text"], d)
    if why:
        return {"text": base, "tier": "offline", "label": f"written by code (model draft rejected: it {why})",
                "rejected_draft": r["text"]}
    return r
