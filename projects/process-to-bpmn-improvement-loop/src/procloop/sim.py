"""Seeded process simulator (stands in for production) and the log miner."""

import math
import random
import re
from collections import defaultdict

from .ir import walk

N_CASES = 600


def _amount(rng: random.Random) -> int:
    return int(min(max(rng.lognormvariate(8.2, 0.9), 200), 80000))


def cond_true(cond: str, amount: int, rng: random.Random, branch_p: dict) -> bool:
    m = re.search(r"above (\d+)", cond)
    if m:
        return amount > int(m.group(1))
    m = re.search(r"up to (\d+)", cond)
    if m:
        return amount <= int(m.group(1))
    for key, p in branch_p.items():
        if key in cond.lower():
            return rng.random() < p
    return rng.random() < 0.5


def _truth_lookup(table: dict, name: str) -> dict | None:
    for key, v in table.items():
        if key in name.lower():
            return v
    return None


def simulate(proc, prof, branch_p, seed, n=N_CASES, truth_mode=False):
    """prof(task) -> dict(work, wait, rework_p, rework_wait, approve). Returns event list."""
    rng = random.Random(seed)
    events = []
    guards = {t["guards"].lower(): t for t in walk(proc["blocks"]) if t.get("guards")}

    def run(blocks, case, amount, clock):
        for b in blocks:
            if b["t"] == "split":
                taken = cond_true(b["cond"], amount, rng, branch_p)
                clock = run(b["then"] if taken else b["else"], case, amount, clock)
                continue
            p = prof(b)
            rework_p = p.get("rework_p", 0)
            if any(k in b["name"].lower() for k in guards):
                rework_p *= 0.2
            attempt = 0
            while True:
                wait = rng.expovariate(1 / p["wait"]) if p.get("wait") else 0.0
                if b.get("esc") and wait > b["esc"]:
                    wait = b["esc"] + 0.25 * (wait - b["esc"])
                if attempt:
                    wait += p.get("rework_wait", 0) * rng.uniform(0.5, 1.5)
                work = p["work"] * rng.uniform(0.6, 1.4)
                outcome = ""
                if rng.random() < rework_p and attempt < 2:
                    outcome = "incomplete"
                elif truth_mode and p.get("approve"):
                    base, thr, above = p["approve"]
                    outcome = "approved" if rng.random() < (base if amount <= thr else above) else "rejected"
                elif p.get("approve"):
                    outcome = "approved"
                events.append({"case": case, "task": b["name"], "kind": b["kind"], "wait": wait,
                               "work": work, "outcome": outcome, "amount": amount, "attempt": attempt,
                               "start": clock})
                clock += wait + work
                if outcome != "incomplete":
                    break
                attempt += 1
        return clock

    for case in range(n):
        run(proc["blocks"], case, _amount(rng), 0.0)
    return events


def truth_fn(truth):
    def prof(task):
        p = _truth_lookup(truth["tasks"], task["name"])
        if p:
            return p
        return {"work": 5, "wait": 30 if task["kind"] == "user" else 0}
    return prof


def p90(xs):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, math.ceil(0.9 * len(xs)) - 1)] if xs else 0.0


def cycle_stats(events):
    per_case = defaultdict(float)
    touches = defaultdict(int)
    for e in events:
        per_case[e["case"]] += e["wait"] + e["work"]
        touches[e["case"]] += e["kind"] == "user"
    cyc = list(per_case.values())
    n = max(len(cyc), 1)
    return {
        "cases": len(cyc),
        "mean_cycle_min": round(math.fsum(cyc) / n, 1),
        "p90_cycle_min": round(p90(cyc), 1),
        "human_touches": round(math.fsum(touches.values()) / n, 2),
        "within_8h_pct": round(100 * sum(c <= 480 for c in cyc) / n, 1),
    }


def mine(events):
    """Per-task statistics and the approval-by-amount scan, from the log alone."""
    by = defaultdict(list)
    for e in events:
        by[e["task"]].append(e)
    ncases = len({e["case"] for e in events}) or 1
    total = math.fsum(e["wait"] + e["work"] for e in events) / ncases
    tasks = {}
    for name, ev in by.items():
        first = [e for e in ev if e["attempt"] == 0]
        waits = [e["wait"] for e in first]
        again = [e["wait"] for e in ev if e["attempt"] > 0]
        works = [e["work"] for e in ev]
        contrib = math.fsum(e["wait"] + e["work"] for e in ev) / ncases
        decided = [e for e in first if e["outcome"] in ("approved", "rejected")]
        tasks[name] = {
            "kind": ev[0]["kind"],
            "n": len(first),
            "mean_wait": round(math.fsum(waits) / len(first), 1),
            "rework_wait": round(max(0.0, math.fsum(again) / len(again) - math.fsum(waits) / len(first)), 1)
            if again else 0.0,
            "p90_wait": round(p90(waits), 1),
            "median_wait": round(sorted(waits)[len(waits) // 2], 1),
            "mean_work": round(math.fsum(works) / len(ev), 1),
            "share_of_cycle": round(contrib / total, 3) if total else 0,
            "rework_rate": round(sum(e["outcome"] == "incomplete" for e in first) / len(first), 3),
            "decisions": len(decided),
            "approve_rate": round(sum(e["outcome"] == "approved" for e in decided) / len(decided), 3)
            if decided else None,
        }
        if decided:
            tasks[name]["safe_up_to"] = safe_threshold(decided)
    return {"cases": ncases, "mean_cycle_min": round(total, 1), "tasks": tasks}


def safe_threshold(decided, min_n=30, floor=0.97):
    """Largest amount T (1000 grid) such that decisions at or below T are approved at >= floor."""
    best = None
    for t in range(1000, 80001, 1000):
        sub = [e for e in decided if e["amount"] <= t]
        if len(sub) < min_n:
            continue
        if sum(e["outcome"] == "approved" for e in sub) / len(sub) >= floor:
            best = t
    return best


def mined_fn(mined):
    def prof(task):
        m = mined["tasks"].get(task["name"])
        if m:
            return {"work": m["mean_work"], "wait": m["mean_wait"], "rework_p": m["rework_rate"],
                    "rework_wait": m.get("rework_wait", 0), "approve": [1, 0, 1] if m["decisions"] else None}
        return {"work": 0.3 if task["kind"] != "user" else 5, "wait": 0}
    return prof
