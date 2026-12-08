"""Promote a hunt to a detection and measure it by backtest over the full log window."""

from __future__ import annotations

from .agent import hunt_candidates
from .data import HOSTS, TRUTH
from .hunts import HUNTS

WINDOW_DAYS = 3


def backtest(hunt_id: str, suppress: bool) -> dict:
    hunt = HUNTS[hunt_id]
    truth = {t.entity for t in TRUTH if t.hunt == hunt_id}
    alerts = [c for c in hunt_candidates(hunt, HOSTS, suppress) if not c.dismissed]
    tp = [c for c in alerts if c.entity in truth]
    fp = [c for c in alerts if c.entity not in truth]
    reported = {c.entity for c in tp}
    return {
        "alerts": len(alerts), "true_positives": len(tp), "false_positives": len(fp),
        "missed": sorted(truth - reported),
        "fp_rate": round(len(fp) / len(alerts), 3) if alerts else 0.0,
        "alerts_per_day": round(len(alerts) / WINDOW_DAYS, 2),
        "false_entities": [c.entity for c in fp],
    }


def rule_text(hunt_id: str, tuned: bool) -> str:
    h = HUNTS[hunt_id]
    lines = [f"title: {h.title}", f"id: hunt-{h.id.lower()}-{'tuned' if tuned else 'draft'}",
             "status: experimental", f"tags: [attack.{h.technique.lower()}]",
             "detection:", f"  selection: {h.rule_selection}"]
    if tuned:
        lines.append(f"  filter: {h.rule_exclusion[4:-1] if h.rule_exclusion.startswith('NOT (') else h.rule_exclusion}")
        lines.append("  condition: selection and not filter")
    else:
        lines.append("  condition: selection")
    lines.append("level: high")
    return "\n".join(lines)


def promote(hunt_id: str) -> dict:
    draft, tuned = backtest(hunt_id, False), backtest(hunt_id, True)
    return {"hunt": hunt_id, "technique": HUNTS[hunt_id].technique,
            "draft": {"rule": rule_text(hunt_id, False), "backtest": draft},
            "tuned": {"rule": rule_text(hunt_id, True), "backtest": tuned},
            "window": f"{WINDOW_DAYS} days, {len(HOSTS)} hosts"}
