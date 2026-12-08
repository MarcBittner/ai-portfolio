"""Closed-form capacity model (Erlang C), the cheapest-plan search, and the ranked findings the memo cites."""
import math
import re
from dataclasses import asdict
from functools import lru_cache

from devicefleet import sim

WEEKS_PER_MONTH = 4.345
P_BREACH = 0.05


def erlangs(pool: str, mult: float = 1.0) -> float:
    c = sim.POOLS[pool]
    return c["rate"] * mult * c["mean_min"]


def p_wait_over(slots: int, a: float, t_s: float, mean_s: float) -> float:
    if slots <= a:
        return 1.0
    b = 1.0
    for k in range(1, slots + 1):
        b = a * b / (k + a * b)
    c = b / (1 - (a / slots) * (1 - b))
    return c * math.exp(-(slots - a) * t_s / mean_s)


def slots_needed(pool: str, mult: float = 1.0) -> int:
    a, mean_s = erlangs(pool, mult), sim.POOLS[pool]["mean_min"] * 60
    s = max(1, math.floor(a) + 1)
    while p_wait_over(s, a, sim.SLO_P95_WAIT_S, mean_s) > P_BREACH:
        s += 1
    return s


def hosts_needed(pool: str, mult: float = 1.0) -> int:
    return math.ceil(slots_needed(pool, mult) / sim.POOLS[pool]["spp"])


def sim_hosts_needed(pool: str, scenario: str, warm_pct: int = 30) -> int | None:
    for h in range(1, 61):
        plan = sim.Plan(**{**asdict(sim.DEFAULT), _field(pool): h, "warm_pct": warm_pct})
        if sim.run_pool(pool, scenario, plan)["slo_ok"]:
            return h
    return None


def _field(pool: str) -> str:
    return {"ios-sim": "ios_hosts", "android-emu": "android_hosts", "mac-build": "build_hosts"}[pool]


def model_vs_sim() -> list[dict]:
    rows = []
    for scenario, mult in (("steady", 1.0), ("growth", 2.0)):
        for pool in sim.POOLS:
            rows.append({"scenario": scenario, "pool": pool, "erlang_hosts": hosts_needed(pool, mult),
                         "sim_hosts": sim_hosts_needed(pool, scenario), "offered_erlangs": round(erlangs(pool, mult), 1)})
    return rows


@lru_cache(maxsize=64)
def _best(scenario: str) -> dict:
    best = None
    for warm in (10, 20, 30, 40, 50):
        picks = {}
        for pool in sim.POOLS:
            start = max(1, math.floor(erlangs(pool, max(v for _, v in sim.SCENARIOS[scenario]["mult"])) / sim.POOLS[pool]["spp"]))
            for h in range(start, 61):
                plan = sim.Plan(**{**asdict(sim.DEFAULT), _field(pool): h, "warm_pct": warm})
                if sim.run_pool(pool, scenario, plan)["slo_ok"]:
                    picks[pool] = h
                    break
        if len(picks) < len(sim.POOLS):
            continue
        plan = sim.Plan(ios_hosts=picks["ios-sim"], android_hosts=picks["android-emu"], build_hosts=picks["mac-build"], warm_pct=warm)
        res = sim.run(scenario, plan)
        if res["pass"] and (best is None or res["cost_h"] < best["result"]["cost_h"]):
            best = {"plan": asdict(plan), "result": res}
    return best or {}


def tune(scenario: str) -> dict:
    b = _best(scenario)
    return {"found": bool(b), "tried": 5 * 3, **b}


def roadmap(growth_pct: float, base: sim.Plan = sim.DEFAULT) -> list[dict]:
    g = 1 + growth_pct / 100
    rows = []
    for pool, cfg in sim.POOLS.items():
        slots = base.hosts(pool) * cfg["spp"]
        a0, mean_s = erlangs(pool), cfg["mean_min"] * 60
        if p_wait_over(slots, a0, sim.SLO_P95_WAIT_S, mean_s) > P_BREACH:
            month = 0.0
        elif g <= 1:
            month = None
        else:
            month = next((m / 10 for m in range(0, 361)
                          if p_wait_over(slots, a0 * g ** (m / 10), sim.SLO_P95_WAIT_S, mean_s) > P_BREACH), None)
        lead_m = cfg["lead_weeks"] / WEEKS_PER_MONTH
        order_by = None if month is None else round(month - lead_m, 1)
        rows.append({"pool": pool, "label": cfg["label"], "hosts": base.hosts(pool), "slots": slots, "lead_weeks": cfg["lead_weeks"],
                     "breach_month": None if month is None else round(month, 1), "order_by_month": order_by,
                     "late": order_by is not None and order_by < 0})
    return sorted(rows, key=lambda r: (r["order_by_month"] is None, r["order_by_month"] or 0))


def findings(scenario: str, growth_pct: float, plan: sim.Plan = sim.DEFAULT) -> list[dict]:
    out = []
    for r in roadmap(growth_pct):
        if r["breach_month"] is None:
            continue
        when = "already" if r["breach_month"] == 0 else f"in {r['breach_month']} months"
        late = f"; hosts take {r['lead_weeks']} weeks to get, so the order date is {abs(r['order_by_month'])} months past" if r["late"] else f"; order {r['order_by_month']} months from now"
        out.append({"kind": "capacity", "pool": r["pool"], "late": r["late"],
                    "text": f"{r['pool']} breaches its wait target {when} at {growth_pct:g}% monthly growth with {r['hosts']} hosts{late}.",
                    "nums": [r["breach_month"], r["hosts"], r["lead_weeks"], growth_pct, abs(r["order_by_month"])]})
    res = sim.run(scenario, plan)
    for p in res["pools"]:
        if not p["slo_ok"]:
            out.append({"kind": "load", "pool": p["pool"], "late": False,
                        "text": f"In {sim.SCENARIOS[scenario]['label']}, {p['pool']} p95 wait is {p['p95_wait_s']:g} s and {p['failed_pct']:g}% of sessions are rejected or time out.",
                        "nums": [p["p95_wait_s"], p["failed_pct"]]})
    t = tune(scenario)
    if t["found"] and not res["pass"]:
        d = round(t["result"]["cost_h"] - res["cost_h"], 2)
        out.append({"kind": "fix", "pool": "", "late": False,
                    "text": f"The cheapest passing plan for {sim.SCENARIOS[scenario]['label']} uses {t['plan']['ios_hosts']} iOS hosts, {t['plan']['android_hosts']} Android hosts, {t['plan']['build_hosts']} build hosts and {t['plan']['warm_pct']}% warm, which costs {d:g} dollars an hour more.",
                    "nums": [t["plan"]["ios_hosts"], t["plan"]["android_hosts"], t["plan"]["build_hosts"], t["plan"]["warm_pct"], d]})
    for i, f in enumerate(out, 1):
        f["id"] = f"F{i}"
    return out


NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")
IDS = re.compile(r"\[(F\d+)\]")


def verify_memo(text: str, fs: list[dict]) -> dict:
    by_id = {f["id"]: f for f in fs}
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    if not lines:
        return {"valid": False, "reason": "empty answer", "lines": []}
    checked, problems = [], []
    for ln in lines:
        cited = IDS.findall(ln)
        body = re.sub(r"^\s*\d+[.)]\s*", "", IDS.sub("", ln))
        bad_ids = [c for c in cited if c not in by_id]
        allowed = {round(float(n), 1) for c in cited if c in by_id for n in by_id[c]["nums"]}
        bad_nums = [n for n in NUM.findall(body) if round(float(n), 1) not in allowed]
        if not cited:
            problems.append("a line cites no finding")
        if bad_ids:
            problems.append(f"unknown id {','.join(bad_ids)}")
        if bad_nums:
            problems.append(f"number {bad_nums[0]} is not in the cited finding")
        checked.append({"text": ln, "cited": cited, "ok": bool(cited) and not bad_ids and not bad_nums})
    return {"valid": not problems, "reason": "; ".join(dict.fromkeys(problems)), "lines": checked}


def offline_memo(fs: list[dict]) -> str:
    ranked = sorted(fs, key=lambda f: (not f["late"], f["kind"] != "capacity"))[:3]
    return "\n".join(f"{i}. {f['text']} [{f['id']}]" for i, f in enumerate(ranked, 1))
