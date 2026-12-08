"""Evaluates a decision set against a customer's requirements; computes cost, schedule and the
cheapest compliant configuration by exhaustive search."""

from __future__ import annotations

import functools
import itertools
from typing import Any

from . import data

Decisions = dict[str, str]


def valid_decisions(d: Any) -> bool:
    return (
        isinstance(d, dict)
        and set(d) == set(data.OPTIONS)
        and all(isinstance(v, str) and v in data.OPTIONS[k] for k, v in d.items())
    )


def cost_lines(d: Decisions) -> list[dict[str, Any]]:
    out = []
    for k in data.BASE_ORDER:
        label, cost, weeks = data.OPTIONS[k][d[k]]
        out.append({"decision": k, "choice": d[k], "label": label, "cost": cost, "weeks": weeks,
                    "bid": cost > data.PROCUREMENT_LIMIT})
    return out


def schedule(d: Decisions) -> dict[str, Any]:
    lines = {line["decision"]: line for line in cost_lines(d)}
    phases, start = [], 0
    for title, keys in data.GROUPS:
        durations = {k: lines[k]["weeks"] + (data.BID_WEEKS if lines[k]["bid"] else 0) for k in keys}
        length = max(durations.values())
        critical = max(keys, key=lambda k: durations[k])
        phases.append({"title": title, "start": start, "end": start + length, "weeks": length,
                       "critical": critical, "decisions": keys,
                       "bids": [k for k in keys if lines[k]["bid"]]})
        start += length
    return {"phases": phases, "total_weeks": start}


def evaluate(customer_id: str, d: Decisions, extra: list[str] | None = None) -> dict[str, Any]:
    return _eval(data.CUSTOMERS[customer_id], d, extra)


def _eval(c: dict[str, Any], d: Decisions, extra: list[str] | None) -> dict[str, Any]:
    reqs = list(dict.fromkeys(c["requirements"] + [r for r in (extra or []) if r in data.REQS]))
    lines = cost_lines(d)
    total = sum(x["cost"] for x in lines)
    sched = schedule(d)
    checks = [{"id": r, "name": data.REQS[r]["name"], "ok": data.REQS[r]["ok"](d),
               "why": data.REQS[r]["why"], "added": r not in c["requirements"]} for r in reqs]
    checks.append({"id": "budget", "name": f"Within the funded budget of ${c['budget']:,}",
                   "ok": total <= c["budget"],
                   "why": f"Program cost is ${total:,}.", "added": False})
    checks.append({"id": "schedule", "name": f"Live within {c['weeks']} weeks",
                   "ok": sched["total_weeks"] <= c["weeks"],
                   "why": f"Schedule is {sched['total_weeks']} weeks including competitive bids.",
                   "added": False})
    failed = [x for x in checks if not x["ok"]]
    return {"checks": checks, "failed": [x["id"] for x in failed], "ready": not failed,
            "cost": total, "lines": lines, "schedule": sched,
            "bids": [x["decision"] for x in lines if x["bid"]]}


def _all_decisions():
    keys = list(data.OPTIONS)
    for combo in itertools.product(*(data.OPTIONS[k] for k in keys)):
        yield dict(zip(keys, combo, strict=True))


def _score(customer_id: str | dict, d: Decisions, extra: list[str] | None):
    c = data.CUSTOMERS[customer_id] if isinstance(customer_id, str) else customer_id
    r = _eval(c, d, extra)
    req_fail = sum(1 for x in r["checks"] if not x["ok"] and x["id"] not in ("budget", "schedule"))
    cap_fail = len(r["failed"]) - req_fail
    return (req_fail, cap_fail, r["cost"], r["schedule"]["total_weeks"]), r


def _best(customer_id: str | dict, extra: list[str] | None, key=None):
    return min(_all_decisions(), key=key or (lambda d: _score(customer_id, d, extra)[0]))


def recommend(customer_id: str, extra: list[str] | None = None) -> dict[str, Any]:
    return _recommend(customer_id, tuple(sorted(set(extra or []))))


@functools.lru_cache(maxsize=64)
def _recommend(customer_id: str, extra_key: tuple[str, ...]) -> dict[str, Any]:
    """Meet every requirement first, then the caps, then cost. When the caps cannot be met, price the
    ways out: relax a cap, or drop one requirement."""
    extra = list(extra_key)
    c = data.CUSTOMERS[customer_id]
    best = _best(customer_id, extra)
    res = _score(customer_id, best, extra)[1]
    out: dict[str, Any] = {"decisions": best, "result": res, "tradeoffs": []}
    if res["ready"]:
        return out
    cap_only = all(f in ("budget", "schedule") for f in res["failed"])
    if cap_only:
        fastest = _best(customer_id, extra, lambda d: (
            _score(customer_id, d, extra)[0][0], _score(customer_id, d, extra)[1]["schedule"]["total_weeks"],
            _score(customer_id, d, extra)[1]["cost"]))
        fr = _score(customer_id, fastest, extra)[1]
        out["tradeoffs"].append({"kind": "relax_caps", "name": "Keep every requirement and fund the gap",
                                 "cost": res["cost"], "weeks": res["schedule"]["total_weeks"],
                                 "budget_gap": max(0, res["cost"] - c["budget"]),
                                 "weeks_gap": max(0, res["schedule"]["total_weeks"] - c["weeks"]),
                                 "decisions": best})
        if fr["schedule"]["total_weeks"] < res["schedule"]["total_weeks"]:
            out["tradeoffs"].append({"kind": "fastest", "name": "Keep every requirement, finish sooner",
                                     "cost": fr["cost"], "weeks": fr["schedule"]["total_weeks"],
                                     "budget_gap": max(0, fr["cost"] - c["budget"]),
                                     "weeks_gap": max(0, fr["schedule"]["total_weeks"] - c["weeks"]),
                                     "decisions": fastest})
    reqs = list(dict.fromkeys(c["requirements"] + [r for r in (extra or []) if r in data.REQS]))
    for drop in reqs:
        reduced = dict(c, requirements=[r for r in reqs if r != drop])
        alt = _best(reduced, None)
        ar = _score(reduced, alt, None)[1]
        if ar["ready"]:
            out["tradeoffs"].append({"kind": "drop", "drop": drop,
                                     "name": f"Drop: {data.REQS[drop]['name']}",
                                     "cost": ar["cost"], "weeks": ar["schedule"]["total_weeks"],
                                     "budget_gap": 0, "weeks_gap": 0, "decisions": alt})
    return out
