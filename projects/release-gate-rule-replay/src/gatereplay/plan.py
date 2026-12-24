"""Which test repairs a number of engineer days should buy, and which rule fits best."""

from dataclasses import replace
from datetime import date

import numpy as np
from pydantic import BaseModel, Field

from .replay import Rule, add_up, after_repairs, flow_reasons, flows_in_scope, how_it_got_past, team_table, worth
from .tables import Data, Release

MAX_REPAIRS = 12
MAX_PER_FLOW = 5


class Costs(BaseModel):
    days: float = Field(ge=0, le=1000, allow_inf_nan=False)
    new_test: float = Field(ge=0.5, le=200, allow_inf_nan=False)
    stronger_test: float = Field(ge=0.5, le=200, allow_inf_nan=False)
    steady_test: float = Field(ge=0.5, le=200, allow_inf_nan=False)
    working_env: float = Field(ge=0.5, le=200, allow_inf_nan=False)


def candidates(data: Data, rule: Rule) -> list[dict]:
    """Every repair the records give a reason for, with the hours it touches at most."""
    found: dict[tuple[str, str], dict] = {}

    def add(kind: str, target: str, flow: str, rel: Release, hours: float):
        c = found.setdefault((kind, target), {"id": f"{kind}:{target}", "kind": kind, "target": target, "flow": flow,
                                              "teams": set(), "touches": 0.0})
        c["teams"].add(rel.team)
        c["touches"] += hours

    for rel in data.releases:
        if rel.waiting:
            continue
        for flow, es in rel.escapes.items():
            path, hours = how_it_got_past(rel, flow), worth(es, rule)
            if path == "no_test" and flow not in data.tested_flows:
                add("new_test", flow, flow, rel, hours)
            elif path == "green":
                add("stronger_test", flow, flow, rel, hours)
        for flow, rows in rel.rows.items():
            hours = worth(rel.escapes.get(flow, []), rule)
            for r in rows:
                if r.result == "rerun":
                    add("steady_test", r.test, flow, rel, hours or rule.hold_hours)
                elif r.result in ("blocked", "not_run"):
                    add("working_env", r.test, flow, rel, hours or rule.hold_hours)
    per_flow: dict[str, int] = {}
    out = []
    for c in sorted(found.values(), key=lambda c: (-c["touches"], c["id"])):
        per_flow[c["flow"]] = per_flow.get(c["flow"], 0) + 1
        if c["id"] not in rule.done and per_flow[c["flow"]] <= MAX_PER_FLOW:
            out.append(c | {"teams": sorted(c["teams"])})
    return out


def _team_values(data: Data, rule: Rule, repairs: list[dict]) -> dict[str, np.ndarray]:
    """For every subset of the repairs, what the gate is worth to each team. Each flow of a release is worked
    out once per subset of the few repairs that touch it, then spread over all subsets."""
    subsets = np.arange(1 << len(repairs))
    done = set(rule.done)
    values: dict[str, np.ndarray] = {}
    for rel in data.releases:
        if rel.waiting:
            continue
        held = np.zeros(len(subsets), bool)
        value = values.setdefault(rel.team, np.zeros(len(subsets)))
        for flow in flows_in_scope(rel, rule):
            bits = [i for i, r in enumerate(repairs) if r["flow"] == flow]
            local = sum((((subsets >> bit) & 1) << k for k, bit in enumerate(bits)), np.zeros_like(subsets))
            hold = np.array([bool(flow_reasons(after_repairs(
                rel, flow, done | {repairs[b]["id"] for k, b in enumerate(bits) if s >> k & 1}), flow, rule))
                for s in range(1 << len(bits))])[local]
            held |= hold
            value += hold * worth(rel.escapes.get(flow, []), rule)
        value -= held * rule.hold_hours
    return values


def plan(data: Data, rule: Rule, costs: Costs) -> dict:
    every = candidates(data, rule)
    repairs = [c | {"days": getattr(costs, c["kind"])} for c in every[:MAX_REPAIRS]]
    values = _team_values(data, rule, repairs)
    total = sum((np.maximum(v, 0) for v in values.values()), np.zeros(1 << len(repairs)))
    subsets = np.arange(len(total))
    days = sum((((subsets >> i) & 1) * r["days"] for i, r in enumerate(repairs)), np.zeros(len(total)))
    best = _best(total, days, costs.days)
    chosen, left = [], []
    for i, r in enumerate(repairs):
        gain = round(float(total[best | 1 << i] - total[best & ~(1 << i)]), 1)
        (chosen if best >> i & 1 else left).append({k: v for k, v in r.items() if k != "touches"} | {"gain": gain})
    more = np.flatnonzero(total > total[best] + 1e-9)
    step = None
    if len(more):
        wider = float(days[more].min())
        b = _best(total, days, wider)
        step = {"days": wider, "extra_days": round(wider - costs.days, 1), "value": round(float(total[b]), 1),
                "adds": [r["id"] for i, r in enumerate(repairs) if (b & ~best) >> i & 1],
                "drops": [r["id"] for i, r in enumerate(repairs) if (best & ~b) >> i & 1]}
    order = {"key": lambda c: (-c["gain"], c["days"])}
    return {"base": round(float(total[0]), 1), "value": round(float(total[best]), 1),
            "days_used": float(days[best]), "days": costs.days,
            "chosen": sorted(chosen, **order), "left": sorted(left, **order), "not_weighed": len(every) - len(repairs),
            "teams_on": sorted(t for t, v in values.items() if v[best] > 0), "all_teams": sorted(values),
            "next_step": step}


def _best(total: np.ndarray, days: np.ndarray, limit: float) -> int:
    fits = np.flatnonzero(days <= limit + 1e-9)
    top = fits[total[fits] >= total[fits].max() - 1e-9]
    return int(top[np.argmin(days[top])])


def _grid(rule: Rule) -> list[Rule]:
    reruns = [("accept", rule.flicker_percent), ("hold", rule.flicker_percent)]
    reruns += [("excuse", p) for p in range(5, 55, 5)]
    return [rule.model_copy(update={"failed": f, "reruns": r, "flicker_percent": p, "unproven": u, "scope": s})
            for f in (True, False) for r, p in reruns for u in (False, True) for s in ("changed", "all")]


def _pick(data: Data, rule: Rule) -> tuple[Rule, dict]:
    """The setting worth most when every team may choose on or off. A tie goes to the fewer holds."""
    best = None
    for r in _grid(rule):
        teams = team_table(data, r)
        totals = add_up([t for t in teams if t["net"] > 0])
        key = (totals["net"], -totals["holds"])
        if best is None or key > best[0]:
            best = (key, r.model_copy(update={"teams_off": [t["team"] for t in teams if t["net"] <= 0]}), totals)
    return best[1], best[2]


def _known_before(rel: Release, day: date) -> Release:
    """The release without the defects nobody had found yet on that day."""
    known = {f: [e for e in es if e.found < day] for f, es in rel.escapes.items()}
    return replace(rel, escapes={f: es for f, es in known.items() if es})


def best_rule(data: Data, rule: Rule) -> dict:
    """The best setting in hindsight, and how a setting chosen on the first two thirds did on the last third."""
    shipped = [r for r in data.releases if not r.waiting]
    picked, totals = _pick(Data(shipped, data.tested_flows), rule)
    out = {"rule": picked.model_dump(), "best": totals, "check": None}
    cut = len(shipped) * 2 // 3
    if cut:
        learned, _ = _pick(Data([_known_before(r, shipped[cut].day) for r in shipped[:cut]], data.tested_flows), rule)
        late = team_table(Data(shipped[cut:], data.tested_flows), learned)
        t = add_up([x for x in late if x["on"]])
        out["check"] = {"learned_on": cut, "checked_on": len(shipped) - cut, "from": shipped[cut].day.isoformat(),
                        "stopped": t["stopped"], "escapes": sum(x["escapes"] for x in late),
                        "good_held": t["good_held"], "net": t["net"]}
    return out
