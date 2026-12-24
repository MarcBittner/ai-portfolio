"""Run the coming week through the live rules, and catch a rule that starts stopping the wrong people."""
from collections import deque
from datetime import timedelta

import numpy as np

from . import sample
from .dataset import DAY, Frame, running_distinct
from .rules import NUMERIC, SIGNALS, Condition, Rule, decide, matches, without_rule

FLOOR = 10
TIMES_BUSIEST = 2
BROKEN_SHARE = 0.5
SHARED = {"accounts_on_device": ("device_id", "account_id"), "networks_on_device": ("device_id", "network_id"),
          "accounts_on_payout": ("payout_id", "account_id")}


def busiest_day(at: np.ndarray) -> int:
    """Most hits in any 24 hours."""
    window, most = deque(), 0
    for t in at:
        window.append(t)
        while window[0] <= t - DAY:
            window.popleft()
        most = max(most, len(window))
    return most


def as_known_at(frame: Frame, last: int, rows: np.ndarray) -> dict[str, np.ndarray]:
    """Signals for these rows with the sharing counts as they stand at row `last`, not when each row came in."""
    known = {name: frame.signal(name)[rows] for name in NUMERIC}
    past = frame.rows[:last + 1]
    for name, (key, value) in SHARED.items():
        latest = {}
        for r, count in zip(past, running_distinct([getattr(r, key) for r in past], [getattr(r, value) for r in past]),
                            strict=True):
            latest[getattr(r, key)] = count
        known[name] = np.array([latest[getattr(frame.rows[i], key)] for i in rows])
    return known


def diagnose(frame: Frame, start: int, last: int, rows: np.ndarray, rule: Rule) -> dict | None:
    """The signal most of the spike shows at values that twelve weeks of history never reached.

    A bigger farm also pushes the signal the rule catches farms with past its record. So that signal alone is no proof
    of a fault: `independent` says whether another one broke, which the rule does not use to catch fraud.
    """
    known = as_known_at(frame, last, rows)
    used = {c.signal for c in rule.conditions if c.op == ">="}
    broken = []
    for name in NUMERIC:
        top = float(frame.signal(name)[:start].max())
        beyond = known[name] > top
        if beyond.mean() >= BROKEN_SHARE:
            broken.append({"signal": name, "label": SIGNALS[name][0], "history_max": top,
                           "now": float(known[name].max()), "share": float(beyond.mean()),
                           "independent": name not in used, "rows": rows[beyond]})
    broken.sort(key=lambda b: (not b["independent"], -b["share"]))
    return broken[0] if broken else None


def run(policy: list[Rule], scenario: str) -> dict:
    frame, start, truth = sample.week(scenario)
    hits = {r.id: matches(r, frame) for r in policy}
    limits = {id: max(FLOOR, TIMES_BUSIEST * busiest_day(frame.at[:start][hit[:start]])) for id, hit in hits.items()}
    active, seen, alarm = list(policy), {id: deque() for id in hits}, None
    decisions = np.zeros(len(frame), dtype=np.int8)
    decided = decide(active, frame)
    for i in range(start, len(frame)):
        decisions[i] = decided[i]
        for rule in active if alarm is None else []:
            if not hits[rule.id][i]:
                continue
            window = seen[rule.id]
            window.append(i)
            while frame.at[window[0]] <= frame.at[i] - DAY:
                window.popleft()
            if len(window) > limits[rule.id]:
                alarm = raise_alarm(frame, start, i, np.array(window), rule, limits[rule.id], active, truth, hits)
                if alarm["kind"] == "fault":
                    active = without_rule(active, rule.id)
                    decided = decide(active, frame)
                break

    out, last = (alarm["rule_id"], alarm.pop("row")) if alarm and alarm["kind"] == "fault" else (None, len(frame) - 1)
    if alarm:
        alarm.pop("row", None)
    first = sample.START + timedelta(days=sample.HISTORY_DAYS)
    day_of = np.floor((frame.at[start:] - frame.at[start]) / DAY + (frame.at[start] / DAY) % 1).astype(int)
    days = [{"date": (first + timedelta(days=d)).date().isoformat(), "total": int((day_of == d).sum()),
             "hits": {id: int((hit[start:] & (day_of == d)).sum()) for id, hit in hits.items()},
             "acted": {id: int((hit[start:last + 1] & (day_of[:last + 1 - start] == d)).sum()) if id == out else None
                       for id, hit in hits.items()},
             "stopped": int(((decisions[start:] > 0) & (day_of == d)).sum())} for d in range(7)]
    return {"scenario": scenario, "days": days, "limits": limits, "alarm": alarm,
            "names": {r.id: r.name for r in policy},
            "total": len(frame) - start, "stopped": int((decisions[start:] > 0).sum())}


def raise_alarm(frame, start, i, window, rule, limit, active, truth, hits) -> dict:
    odd = diagnose(frame, start, i, window, rule)
    broken = odd if odd and odd["independent"] else None
    others = decide(without_rule(active, rule.id), frame)
    alone = [int(j) for j in window if others[j] == 0]
    release = [j for j in alone if broken and j in set(broken["rows"].tolist())]
    later = [j for j in range(i + 1, len(frame)) if hits[rule.id][j] and others[j] == 0]
    held = [{"cashout_id": r.cashout_id, "account_id": r.account_id, "amount": r.amount, "phone": r.device_id,
             "accounts_on_phone": int(count), "release": j in release, "real": not truth[r.cashout_id]}
            for j, r, count in zip(alone, (frame.rows[j] for j in alone),
                                   as_known_at(frame, i, np.array(alone, dtype=int))["accounts_on_device"], strict=True)]
    return {
        "row": i, "kind": "fault" if broken else "attack", "rule_id": rule.id, "rule_name": rule.name, "limit": limit,
        "at": frame.rows[i].requested_at.isoformat(timespec="minutes"), "hits": len(window),
        "signal": {k: v for k, v in odd.items() if k != "rows"} if odd else None,
        "held": held, "release_count": len(release),
        "release_amount": round(sum(frame.rows[j].amount for j in release), 2),
        "avoided_real": sum(not truth[frame.rows[j].cashout_id] for j in later) if broken else 0,
        "fix": fix(rule, broken).model_dump() if broken else None}


def fix(rule: Rule, broken: dict) -> Rule:
    limit = Condition(signal=broken["signal"], op="<=", value=broken["history_max"])
    kept = [c for c in rule.conditions if (c.signal, c.op) != (limit.signal, limit.op)]
    return rule.model_copy(update={"conditions": [*kept, limit][-5:]})
