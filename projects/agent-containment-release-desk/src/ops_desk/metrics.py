"""Scorecard, containment ranges and journey ranking, all computed from the contact log."""
from __future__ import annotations

import math
from collections import Counter

from .data import AGENT_COST, CHANNELS, CONVS, HUMAN_COST, JOURNEYS, MONTHLY_SCALE, reason_label

CSAT_FLOOR = 4.0
SAVING_PER_CONTACT = round(sum(HUMAN_COST[c] - AGENT_COST[c] for c in CHANNELS) / len(CHANNELS), 2)


def wilson(k: int, n: int, z: float = 1.645) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round(max(0.0, (c - m) / d), 3), round(min(1.0, (c + m) / d), 3))


def csat(rows: list[dict]) -> float | None:
    v = [r["csat"] for r in rows if r["csat"] is not None]
    return round(sum(v) / len(v), 2) if v else None


def summarize(rows: list[dict]) -> dict:
    n = len(rows)
    k = sum(1 for r in rows if r["contained"])
    lo, hi = wilson(k, n)
    return {"n": n, "contained": k, "containment": round(k / n, 3) if n else 0.0, "ci90": [lo, hi], "csat": csat(rows),
            "responses": sum(1 for r in rows if r["csat"] is not None)}


def by_channel(rows: list[dict] | None = None) -> dict:
    rows = CONVS if rows is None else rows
    return {c: summarize([r for r in rows if r["channel"] == c]) for c in CHANNELS}


def handoff_reasons(rows: list[dict] | None = None) -> list[dict]:
    rows = CONVS if rows is None else rows
    cnt = Counter(r["reason"] for r in rows if not r["contained"])
    tot = sum(cnt.values()) or 1
    return [{"reason": k, "label": reason_label(k), "count": v, "share": round(v / tot, 3)} for k, v in cnt.most_common()]


def cost_per_contact(rows: list[dict]) -> float:
    if not rows:
        return 0.0
    return round(sum(AGENT_COST[r["channel"]] + (0 if r["contained"] else HUMAN_COST[r["channel"]]) for r in rows) / len(rows), 2)


def journeys() -> list[dict]:
    out = []
    for jid, name, vol, needs, _base, *_ in JOURNEYS:
        rows = [r for r in CONVS if r["journey"] == jid]
        s = summarize(rows)
        rs = Counter(r["reason"] for r in rows if not r["contained"])
        fixable = sum(v for k, v in rs.items() if k != "policy_required")
        n = max(1, s["n"])
        ceiling = round(1 - rs.get("policy_required", 0) / n, 3)
        lo, hi = s["ci90"]
        target = [round(s["containment"], 2), round(min(ceiling, s["containment"] + 0.6 * fixable / n), 2)]
        monthly_saving = round(vol * (target[1] - target[0]) * SAVING_PER_CONTACT)
        out.append({
            "id": jid, "name": name, "monthly_contacts": vol, "requires_person": needs, "n": s["n"], "containment": s["containment"], "ci90": [lo, hi],
            "csat": s["csat"], "ceiling": ceiling, "target_range": target, "cost_per_contact": cost_per_contact(rows),
            "avoidable_handoffs": fixable, "top_reason": reason_label(rs.most_common(1)[0][0]) if rs else "",
            "monthly_value": monthly_saving if not needs else 0,
            "assumptions": ("Policy requires a person for every contact here, so the target is intake quality, not containment."
                            if needs else "Range = observed to observed plus 60% of handoffs that are not policy-required; ceiling is the share a policy never allows."),
        })
    for j in out:
        j["priority"] = round(j["monthly_value"] / 1000, 1)
    out.sort(key=lambda j: -j["priority"])
    for i, j in enumerate(out, 1):
        j["rank"] = i
    return out


def overview() -> dict:
    s = summarize(CONVS)
    return {"sample": len(CONVS), "monthly_contacts": sum(j[2] for j in JOURNEYS), "scale": MONTHLY_SCALE, "overall": s,
            "csat_floor": CSAT_FLOOR, "channels": by_channel(), "reasons": handoff_reasons(), "cost_per_contact": cost_per_contact(CONVS)}


def cases(journey: str = "", channel: str = "", outcome: str = "", reason: str = "", limit: int = 30) -> list[dict]:
    rows = [r for r in CONVS if (not journey or r["journey"] == journey) and (not channel or r["channel"] == channel)
            and (not outcome or (outcome == "contained") == r["contained"]) and (not reason or r["reason"] == reason)]
    return [{**r, "reason_label": reason_label(r["reason"])} for r in rows[:limit]]
