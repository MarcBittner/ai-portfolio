from __future__ import annotations

from typing import Any


def markdown(c: dict, built: dict, scores: dict[str, Any], dx: dict, risk_list: list[dict]) -> str:
    L = [f"# Iteration report: {c['name']}", ""]
    if built["ready"]:
        L.append("Eval set status: READY. Every item is grounded in a current document.")
    else:
        L.append(f"Eval set status: DRAFT, not ready for the customer. {len(built['quarantined'])} item(s) are excluded until open items below are resolved.")
    L += ["", f"{built['gating']} of {len(built['items'])} items are in the scoring set.", "",
          "| Workflow | Accuracy | Answered correctly | Cited superseded | Declined unanswerable |", "|---|---|---|---|---|"]
    for wf, s in scores.items():
        L.append(f"| {wf} | {s['accuracy']:.0%} | {s['passed']}/{s['n']} | {s['stale']} | {s['abstain_ok']}/{s['abstain_n']} |")
    L += ["", "## What failed in the latest iteration", ""]
    if not dx["failures"]:
        L.append("Nothing in the scoring set.")
    for f in dx["failures"]:
        L.append(f"- {f['id']}: {f['detail']}. Fix: {f['fix']}")
    L += ["", "## Open items for the customer", ""]
    L += [f"- ({r['severity']}) {r['text']}. {r['why']} Sources: {', '.join(r['sources'])}" for r in risk_list] or ["- None."]
    return "\n".join(L) + "\n"
