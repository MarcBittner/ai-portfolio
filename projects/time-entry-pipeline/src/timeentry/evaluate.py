"""One-command eval over seeded labelled days: python -m timeentry.evaluate [--gate]."""

from __future__ import annotations

import sys
import time

from .data import Event, generate_day
from .pipeline import attribute, group, run

SEEDS = range(100, 160)
GATE = {"wrong_assign_rate_max": 0.04, "coverage_min": 0.90, "billed_error_min_max": 6.0,
        "recovered_hours_min": 0.90, "events_per_s_min": 20000}


def evaluate() -> dict:
    ev_total = assigned = wrong = amb_total = amb_abstain = 0
    gold_min = pred_min = 0
    entry_err: list[int] = []
    misses: dict[str, int] = {}
    for seed in SEEDS:
        events = generate_day(seed)
        atts = attribute(events)
        for e, a in zip(events, atts, strict=True):
            ev_total += 1
            if e.ambiguous:
                amb_total += 1
            if a.matter is None:
                amb_abstain += 1 if e.ambiguous else 0
                continue
            assigned += 1
            wrong += a.matter != e.gold
            if a.matter != e.gold:
                misses[f"{e.source}: {e.title}"] = misses.get(f"{e.source}: {e.title}", 0) + 1
        gold = group(events, [e.gold for e in events])
        pred = group(events, [a.matter for a in atts])
        gold_min += sum(g.billed_min for g in gold)
        pred_min += sum(p.billed_min for p in pred if any(
            events_by(events, i).gold == p.matter for i in p.event_ids))
        gmap = {tuple(g.event_ids): g.billed_min for g in gold}
        for p in pred:
            if tuple(p.event_ids) in gmap:
                entry_err.append(abs(p.billed_min - gmap[tuple(p.event_ids)]))
    big = [e for s in range(20) for e in generate_day(s, 40)]
    for i, e in enumerate(big):
        big[i] = Event(f"e{i}", i * 3, e.dur, e.source, e.title, e.detail, e.gold, e.ambiguous)
    t0 = time.perf_counter()
    run(big * 5)
    eps = len(big) * 5 / (time.perf_counter() - t0)
    exact = sum(1 for x in entry_err if x == 0)
    return {
        "days": len(SEEDS), "events": ev_total,
        "coverage": round(assigned / ev_total, 4),
        "wrong_assign_rate": round(wrong / max(assigned, 1), 4),
        "ambiguous_events": amb_total,
        "ambiguous_left_for_review": round(amb_abstain / max(amb_total, 1), 4),
        "recovered_hours": round(pred_min / gold_min, 4),
        "entries_matching_gold": len(entry_err), "entries_exact_minutes": exact,
        "billed_error_min_max": float(max(entry_err or [0])),
        "events_per_s": int(eps),
        "wrong_assignments_by_event": dict(sorted(misses.items(), key=lambda kv: -kv[1])),
    }


def events_by(events: list[Event], eid: str) -> Event:
    return next(e for e in events if e.id == eid)


def gate(r: dict) -> list[str]:
    fails = []
    if r["wrong_assign_rate"] > GATE["wrong_assign_rate_max"]:
        fails.append("wrong_assign_rate")
    if r["coverage"] < GATE["coverage_min"]:
        fails.append("coverage")
    if r["billed_error_min_max"] > GATE["billed_error_min_max"]:
        fails.append("billed_error_min_max")
    if r["recovered_hours"] < GATE["recovered_hours_min"]:
        fails.append("recovered_hours")
    if r["events_per_s"] < GATE["events_per_s_min"]:
        fails.append("events_per_s")
    return fails


def main() -> int:
    r = evaluate()
    for k, v in r.items():
        print(f"{k:28s} {v}")
    fails = gate(r)
    print("GATE", "PASS" if not fails else "FAIL " + ", ".join(fails))
    return 1 if fails and "--gate" in sys.argv else 0


if __name__ == "__main__":
    sys.exit(main())
