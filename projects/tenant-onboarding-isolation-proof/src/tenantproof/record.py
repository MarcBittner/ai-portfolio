"""Architecture decision record. Facts come from the run; a model may write only the short rationale."""

from __future__ import annotations

from . import llm

SYSTEM = ("You write the rationale paragraph of an architecture decision record for an assessor. Two or three plain "
          "sentences. Use only the facts given. Do not add numbers.")


def write(result: dict, visitor: str = "") -> dict:
    failed = [t for t in result["tests"] if not t["ok"]]
    facts = (f"Tenant {result['tenant']}. Decision: one project per tenant, its own encryption key, default-deny "
             f"network policy, signed images only. Status: {result['status']}. "
             + ("Failed tests: " + "; ".join(f"{t['title']} ({t['detail']})" for t in failed) if failed
                else "All isolation tests passed."))
    reply, tier, label = llm.chat(SYSTEM, facts, 160, visitor)
    if not llm.grounded(reply, facts):
        if reply:
            tier, label = "offline", "model text added facts the run did not compute: template used"
        reply = ("A separate project and key per tenant keeps the isolation boundary where an assessor can inspect it. "
                 + ("The change is held because a boundary test failed." if failed or result["blocked_by"]
                    else "Every boundary was probed in both directions before approval."))
    lines = [f"# ADR: onboard tenant {result['tenant']}", "", "## Facts", facts, "", "## Rationale", reply, "",
             "## Controls evidenced"]
    lines += [f"- {', '.join(e['controls'])}: {e['test']} {e['result']} (sha256 {e['hash'][:16]})" for e in result["evidence"]]
    return {"markdown": "\n".join(lines), "tier": tier, "label": label}
