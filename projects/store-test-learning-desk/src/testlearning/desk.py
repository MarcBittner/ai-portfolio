"""Puts the estimates in the order a store should act on, and says what one more result changes."""
import json
import math
from datetime import date
from pathlib import Path

from .learn import Learner, Rules, judge, split_p, trial_value, win_library
from .ledger import MAX_ROWS, LedgerError, Test

SAMPLE = Path(__file__).parent / "sample"
KNOWN = json.loads((SAMPLE / "stores.json").read_text())
DAY_RATE = 700
SHIP, DROP = 0.9, 0.5


def sample_csv() -> str:
    return (SAMPLE / "ledger.csv").read_text()


def stores(tests: list[Test]) -> list[dict]:
    out = {}
    for t in tests:
        out.setdefault(t.store, []).append(t)
    res = []
    for name, ts in sorted(out.items()):
        known = KNOWN["stores"].get(name)
        if known and known["vertical"] == ts[0].vertical:
            facts = {k: known[k] for k in ("monthly_visitors", "conversion", "order_value")}
        else:
            rate = sum(t.orders_a for t in ts) / sum(t.visitors_a for t in ts)
            facts = {"monthly_visitors": 200_000, "conversion": round(min(.5, max(.001, rate)), 4), "order_value": 80}
        res.append({"name": name, "vertical": ts[0].vertical, "shared": ts[0].shared, "margin": .4,
                    "assumed": not known, **facts})
    return res


def plays(tests: list[Test], changes: dict[str, dict] | None = None) -> dict[str, dict]:
    changes = changes or {}
    return {p: {"exposure": 1.0, "build_days": 5, **KNOWN["plays"].get(p, {}), **changes.get(p, {})}
            for p in sorted({t.play for t in tests})}


def evidence_row(t: Test, j, weight: float = 0.0, points: float = 0.0) -> dict:
    return {"test_id": t.test_id, "store": t.store, "vertical": t.vertical, "ended": t.ended.isoformat(),
            "source": t.source, "shared": t.shared, "raw": math.expm1(t.y) if t.readable else None,
            "visitors_a": t.visitors_a, "orders_a": t.orders_a, "visitors_b": t.visitors_b, "orders_b": t.orders_b,
            "split_p": split_p(t.visitors_a, t.visitors_b), "used": j.used, "reason": j.reason, "warning": j.warning,
            "weight": weight, "points": points}


def recommend(tests: list[Test], store: dict, rules: Rules, changes: dict | None = None,
              learner: Learner | None = None) -> list[dict]:
    learner = learner or Learner(tests, rules)
    out = []
    for name, p in plays(tests, changes).items():
        e = learner.estimate(name, store["name"], store["vertical"])
        used = {c.test.test_id: c for c in e.contributions}
        about = [t for t in tests if t.play == name]
        judged = [(t, judge(t, store["name"], rules)) for t in about]
        lib = win_library(tests, name)
        value = trial_value(e.mean, e.var, store["monthly_visitors"] / 30 * p["exposure"], store["conversion"],
                            store["order_value"], store["margin"], p["build_days"] * DAY_RATE)
        own = [t for t, j in judged if j.used and t.store == store["name"]]
        # After a clean test at this store the question is no longer "test it?" but "ship it?".
        status = "test"
        if own:
            status = "ship" if e.p_better >= SHIP else "drop" if e.p_better < DROP else "rerun"
        out.append({
            "play": name, "exposure": p["exposure"], "build_days": p["build_days"], "status": status,
            "own_tests": [t.test_id for t in own],
            "uplift": e.uplift, "low": e.low, "high": e.high, "p_better": e.p_better,
            "library_uplift": lib.uplift, "library_wins": lib.wins,
            "gain": value.gain, "net": value.net, "smallest_visible": value.smallest_visible,
            "evidence": sorted((evidence_row(t, j, used[t.test_id].weight if t.test_id in used else 0,
                                             used[t.test_id].points if t.test_id in used else 0) for t, j in judged),
                               key=lambda r: (not r["used"], -abs(r["points"]), r["test_id"]))})
    order = {"test": 0, "ship": 1, "rerun": 2, "drop": 3}
    return sorted(out, key=lambda r: (order[r["status"]], -r["net"], r["play"]))


def library_pick(rows: list[dict]) -> dict | None:
    fresh = [r for r in rows if r["status"] == "test" and r["library_wins"]]
    return max(fresh, key=lambda r: r["library_uplift"], default=None)


def result_row(tests: list[Test], store: dict, play: str, planned: int, counts: tuple[int, int, int, int],
               ended: date | None = None) -> Test:
    if len(tests) >= MAX_ROWS:
        raise LedgerError([f"The ledger is full: {MAX_ROWS} tests is the most this desk reads"])
    va, oa, vb, ob = counts
    problems = [f"{n} orders is more than its visitors" for n, v, o in (("Version A", va, oa), ("Version B", vb, ob))
                if o > v]
    if not va or not vb:
        problems.append("Both versions need visitors")
    if problems:
        raise LedgerError(problems)
    taken, n = {t.test_id for t in tests}, len(tests) + 1
    while f"T{n:03}" in taken:
        n += 1
    shared = all(t.shared for t in tests if t.store == store["name"])
    return Test(f"T{n:03}", ended or max(t.ended for t in tests), store["name"], store["vertical"], play, "log",
                shared, planned, va, oa, vb, ob)


def learned(tests: list[Test], new: Test, rules: Rules) -> dict:
    """What the new result moved, at this store and at every other one."""
    before, after = Learner(tests, rules), Learner([*tests, new], rules)
    j = judge(new, new.store, rules)
    moves = []
    for s in stores([*tests, new]):
        b = before.estimate(new.play, s["name"], s["vertical"])
        a = after.estimate(new.play, s["name"], s["vertical"])
        moves.append({"store": s["name"], "own": s["name"] == new.store, "before": b.uplift, "after": a.uplift,
                      "low": a.low, "high": a.high, "p_better": a.p_better})
    moves.sort(key=lambda m: (not m["own"], -abs(m["after"] - m["before"]), m["store"]))
    return {"test_id": new.test_id, "play": new.play, "store": new.store, "used": j.used, "reason": j.reason,
            "warning": j.warning, "shared": new.shared, "raw": math.expm1(new.y) if new.readable else None,
            "split_p": split_p(new.visitors_a, new.visitors_b), "moves": moves}
