"""Blameless postmortem draft built from the incident timeline and the investigation."""

from __future__ import annotations

import re

from . import tools
from .rollout import RATE_PER_MIN
from .runbooks import RUNBOOKS
from .telemetry import OBJECTIVE_P99_MS, Scenario

BLAME_WORDS = re.compile(r"\b(blame|careless|negligen\w*|incompeten\w*|sloppy|fault of|should have known|irresponsible|\w+'s mistake)\b", re.I)


def blameless(text: str) -> bool:
    return not BLAME_WORDS.search(text)


def draft(s: Scenario, inv: dict, decision: str | None = None) -> dict:
    concl = inv["conclusion"]
    if concl["verdict"] != "action":
        why = "no customer impact" if concl["root_cause"] else "root cause not established"
        return {"needed": False, "reason": f"No postmortem drafted: {why}.", "scenario": s.id}
    p99, err = s.series["p99_ms"], s.series["err_pct"]
    base_err = tools.metric(s, "err_pct")["baseline"]
    onset = tools.metric(s, "p99_ms")["onset"] or s.ta - 5
    mins = sum(1 for t in range(onset, s.ta + 1) if p99[t] > OBJECTIVE_P99_MS or err[t] > 0.1)
    failed = int(sum(max(0.0, err[t] - base_err) / 100 * RATE_PER_MIN for t in range(onset, s.ta + 1)))
    rel = lambda t: f"T{t - s.ta:+d} min"  # noqa: E731
    timeline = [{"t": rel(e["t"]), "text": f"{e['type'].replace('_', ' ')}: {e['service']} {e.get('version', '')} {e['note']}".replace("  ", " ")} for e in s.events if s.ta - 30 <= e["t"] <= s.ta]
    timeline += [{"t": rel(onset), "text": "order p99 leaves its baseline (onset detected from telemetry)"}, {"t": rel(s.ta), "text": f"alert {s.alert['name']} fires"}]
    if decision:
        timeline.append({"t": "after alert", "text": f"proposed action {decision} by the on-call approver (simulated)"})
    timeline.sort(key=lambda r: int(re.search(r"-?\+?\d+", r["t"]).group()) if r["t"].startswith("T") else 999)
    rb = RUNBOOKS[inv["runbook"]["doc"]] if inv["runbook"] else None
    items = []
    if rb:
        for sentence in re.split(r"(?<=\.)\s+", rb["sections"]["followups"]):
            kind = "detect" if re.search(r"\balert", sentence, re.I) else "prevent"
            items.append({"type": kind, "text": sentence.rstrip("."), "source": f"{inv['runbook']['doc']}#followups"})
    summary = (f"{s.title}. Order p99 exceeded the {OBJECTIVE_P99_MS:g} ms objective for {mins} minutes before the alert; an estimated {failed} orders were rejected. "
               f"Root cause: {concl['label'].lower()}.")
    return {"needed": True, "scenario": s.id, "summary": summary, "impact": {"minutes_over_slo": mins, "estimated_failed_orders": failed, "assumes_orders_per_min": RATE_PER_MIN},
            "timeline": timeline, "root_cause": concl["label"], "evidence": concl["evidence"],
            "went_well": ["The alert fired on a user-facing SLO signal.", "Read-only tools located the cause without touching production.", "Every change was approved by a named person and logged."],
            "action_items": items, "blameless_checked": all(blameless(x) for x in [summary, *[i["text"] for i in items]])}
