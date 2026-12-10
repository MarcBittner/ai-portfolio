"""Reads only the slow traces and says where the time went, down to the statement."""

from __future__ import annotations

import cProfile
import pstats

from . import api_under_test as app
from . import db, slo

CAUSES = {
    "slow_query": "One query reads far more rows than it returns",
    "query_loop": "The same query runs once per item",
    "encoding": "Python spends the time building the response",
    "network": "The time is spent sending, below the application",
}
FIXES = {
    "add_index": "Add an index on trades (instrument_id, ts)",
    "batch_lookup": "Look up all symbols in one query",
    "paginate": "Return pages of 500 rows",
    "drain_host": "Take api-2 out of the load balancer",
}
FIX_FOR = {"slow_query": "add_index", "query_loop": "batch_lookup", "encoding": "paginate", "network": "drain_host"}
LOOP_AT = 10


def breakdown(trace: dict) -> dict[str, float]:
    parts = {"slow_query": 0.0, "query_loop": 0.0, "encoding": 0.0, "network": 0.0}
    repeats: dict[str, int] = {}
    for s in trace["spans"]:
        if s["kind"] == "db":
            repeats[s["sql"]] = repeats.get(s["sql"], 0) + 1
    for s in trace["spans"]:
        if s["kind"] == "db":
            parts["query_loop" if repeats[s["sql"]] >= LOOP_AT else "slow_query"] += s["ms"]
        elif s["kind"] == "encode":
            parts["encoding"] += s["ms"]
        elif s["kind"] == "send":
            parts["network"] += s["ms"]
    return parts


def attribute(traces: list[dict]) -> dict | None:
    slow = [t for t in traces if t["ms"] > slo.THRESHOLD_MS]
    if not slow:
        return None
    totals = {k: sum(breakdown(t)[k] for t in slow) for k in CAUSES}
    cause = max(totals, key=totals.get)
    worst = max(slow, key=lambda t: t["ms"])
    kind = {"slow_query": "db", "query_loop": "db", "encoding": "encode", "network": "send"}[cause]
    candidates = [s for s in worst["spans"] if s["kind"] == kind]
    if cause == "query_loop":
        candidates = [s for s in candidates if sum(o.get("sql") == s["sql"] for o in candidates) >= LOOP_AT]
    culprit = max(candidates, key=lambda s: s["ms"])
    return {"cause": cause, "text": CAUSES[cause], "share": round(totals[cause] / sum(t["ms"] for t in slow), 2),
            "trace_id": worst["trace_id"], "span_id": culprit["id"], "fix": FIX_FOR[cause]}


def evidence(sc: app.Scenario, trace: dict, found: dict) -> dict:
    """What an engineer would look at next for this cause."""
    span = next(s for s in trace["spans"] if s["id"] == found["span_id"])
    if found["cause"] in ("slow_query", "query_loop"):
        count = sum(s.get("sql") == span["sql"] for s in trace["spans"])
        return {"title": "The query that caused it", "lines": [
            span["sql"], f"times run in this request: {count}",
            *[f"plan: {line}" for line in db.plan(db.shared(sc.time_index), span["sql"], tuple(span["params"]))],
            f"rows returned: {span['rows']} · SQLite VM steps: {span['steps']:,}"]}
    if found["cause"] == "encoding":
        rows, _ = db.run(db.shared(True), app.RANGE_SQL, (0, 0, sc.window * db.STEP))
        profile = cProfile.Profile()
        profile.runcall(app.encode, rows)
        calls = sorted(((v[1], k[2]) for k, v in pstats.Stats(profile).stats.items()), reverse=True)[:4]
        return {"title": "Python profile (cProfile) of the encoder", "lines": [
            f"{n:>6,} calls  {name}" for n, name in calls] + [f"{len(rows):,} rows, one json.dumps each"]}
    return {"title": "Host evidence (simulated)", "lines": [sc.host_note, "database spans in the same traces stay under 15 ms"]}
