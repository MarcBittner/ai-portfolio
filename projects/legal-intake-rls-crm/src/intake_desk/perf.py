"""Performance lab: real EXPLAIN ANALYZE and timings against the running database, under row-level security."""
from __future__ import annotations

import re
import threading
import time

from . import trace
from .pg import Db

LOCK = threading.Lock()
TIMELINE_SQL = "select kind, body, created_at from activities where lead_id = %s order by created_at desc limit 20"


def pct(vals: list[float], p: float) -> float:
    return round(trace.percentile(vals, p), 2)


def _bench(db: Db, uid: str, sql: str, params: tuple, runs: int) -> dict:
    vals = []
    for _ in range(runs):
        t0 = time.perf_counter()
        with db.as_user(uid, read_only=True, timeout_ms=15000) as s:
            s.rows(sql, *params)
        vals.append((time.perf_counter() - t0) * 1000)
    return {"runs": runs, "p50": pct(vals, 50), "p95": pct(vals, 95), "min": round(min(vals), 2), "max": round(max(vals), 2)}


def _explain(db: Db, uid: str, sql: str, params: tuple) -> tuple[str, float | None, str]:
    with db.as_user(uid, read_only=True, timeout_ms=15000) as s:
        rows = s.rows("explain (analyze, buffers, costs off) " + sql, *params)
    lines = [list(r.values())[0] for r in rows]
    text = "\n".join(lines)
    m = re.search(r"Execution Time: ([\d.]+) ms", text)
    node = next((n for n in ("Index Scan", "Index Only Scan", "Bitmap Heap Scan", "Seq Scan") if n in text), "other")
    return text, float(m.group(1)) if m else None, node


def index_exists(db: Db) -> bool:
    return bool(db.admin_rows("select 1 from pg_indexes where indexname = 'activities_lead_created_idx'"))


def timeline(db: Db, uid: str, lead_id: str, runs: int = 15) -> dict:
    with LOCK:
        plan, ms, node = _explain(db, uid, TIMELINE_SQL, (lead_id,))
        b = _bench(db, uid, TIMELINE_SQL, (lead_id,), runs)
    rows = db.admin_rows("select reltuples::bigint as n, pg_size_pretty(pg_total_relation_size('activities')) as size from pg_class where relname = 'activities'")[0]
    return {"sql": TIMELINE_SQL % "'<lead id>'", "plan": plan, "execution_ms": ms, "node": node, "bench": b,
            "indexed": index_exists(db), "table_rows": rows["n"], "table_size": rows["size"]}


def rls_lab(db: Db, uid: str) -> dict:
    out = {}
    sql = "select count(*) as n, avg(length(body)) as len from {t}"
    with LOCK:
        for t, runs in (("perf_naive", 3), ("perf_wrapped", 9)):
            s_sql = sql.format(t=t)
            plan, ms, _ = _explain(db, uid, s_sql, ())
            b = _bench(db, uid, s_sql, (), runs)
            pol = db.admin_rows("select qual from pg_policies where tablename = %s", t)[0]["qual"]
            with db.as_user(uid, read_only=True) as s:
                n = s.rows(s_sql)[0]["n"]
            out[t] = {"policy": pol, "plan": plan, "execution_ms": ms, "bench": b, "visible_rows": n}
    n_, w_ = out["perf_naive"]["bench"]["p50"], out["perf_wrapped"]["bench"]["p50"]
    out["speedup"] = round(n_ / w_, 1) if w_ else None
    return out


def nplus1(db: Db, uid: str, limit: int = 40) -> dict:
    """The list page needs each lead's latest draft status. Loop of queries versus one LATERAL join."""
    out = {}
    with db.as_user(uid, read_only=True) as s:
        t0 = time.perf_counter()
        before = len(trace.current().spans) if trace.current() else 0
        leads = s.rows("select id from leads where stage = 'new' order by created_at desc limit %s", limit)
        for lead in leads:
            s.rows("select status from drafts where lead_id = %s order by created_at desc limit 1", lead["id"])
        naive_ms = (time.perf_counter() - t0) * 1000
        naive_q = 1 + len(leads)
        t0 = time.perf_counter()
        s.rows("select l.id, d.status from (select id from leads where stage = 'new' order by created_at desc limit %s) l "
               "left join lateral (select status from drafts where lead_id = l.id order by created_at desc limit 1) d on true", limit)
        batched_ms = (time.perf_counter() - t0) * 1000
        del before
    out["naive"] = {"queries": naive_q, "ms": round(naive_ms, 1), "at_2ms_rtt": round(naive_q * 2 + naive_ms, 0)}
    out["batched"] = {"queries": 1, "ms": round(batched_ms, 1), "at_2ms_rtt": round(2 + batched_ms, 0)}
    return out
