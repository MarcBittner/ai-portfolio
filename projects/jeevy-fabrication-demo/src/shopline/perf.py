from __future__ import annotations

import time

from shopline import db

QUERIES = {
    "trace": {
        "title": "Pull the raw trace of one weld joint",
        "why": "What an engineer opens after an inspection finding: every sample of one joint, in time order.",
        "sql": "SELECT ts, amps, volts, gas_lpm FROM {t} WHERE joint_id = 'J-0042-07' ORDER BY ts",
        "index": "CREATE INDEX samples_naive_joint ON samples_naive (joint_id, ts)",
    },
    "window": {
        "title": "One station, one day: gas flow per minute",
        "why": "What a station dashboard asks every few seconds: a station and a time window, bucketed by minute.",
        "sql": "SELECT date_trunc('minute', ts) AS minute, round(avg(gas_lpm)::numeric, 2) AS avg_gas, "
               "round(min(gas_lpm)::numeric, 2) AS min_gas FROM {t} WHERE station_id = 'W-05' "
               "AND ts >= '2026-10-12 00:00+00' AND ts < '2026-10-13 00:00+00' GROUP BY 1 ORDER BY 1",
        "index": "CREATE INDEX samples_naive_station_ts ON samples_naive (station_id, ts)",
    },
    "batch": {
        "title": "Build the training features for every joint",
        "why": "The nightly dataset build: it reads every sample, so no index helps and it belongs in a batch job.",
        "sql": "SELECT joint_id, avg(amps) AS amps, avg(gas_lpm) AS gas, avg((gas_lpm < 10)::int) AS dip "
               "FROM {t} GROUP BY joint_id",
        "index": None,
    },
}
INDEX_NAMES = ("samples_naive_joint", "samples_naive_station_ts")


def _nodes(plan: dict, acc: list[str]) -> list[str]:
    acc.append(plan["Node Type"] + (f" on {plan['Index Name']}" if "Index Name" in plan else ""))
    for p in plan.get("Plans", []):
        _nodes(p, acc)
    return acc


def explain(key: str, table: str) -> dict:
    q = QUERIES[key]
    sql = q["sql"].format(t=table)
    times, plan = [], None
    with db.conn() as c:
        for _ in range(5):
            r = c.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql).fetchone()
            doc = list(r.values())[0][0]
            times.append(doc["Execution Time"])
            plan = doc
    times.sort()
    top = plan["Plan"]
    return {
        "table": table, "ms": round(times[len(times) // 2], 3), "min_ms": round(times[0], 3),
        "nodes": _nodes(top, []), "rows_returned": top.get("Actual Rows"),
        "buffers": plan["Plan"].get("Shared Hit Blocks", 0) + plan["Plan"].get("Shared Read Blocks", 0),
        "planning_ms": round(plan["Planning Time"], 3),
    }


def indexes_present() -> bool:
    n = db.one("SELECT count(*) AS n FROM pg_indexes WHERE tablename='samples_naive' AND indexname = ANY(%s)",
               (list(INDEX_NAMES),))["n"]
    return n == len(INDEX_NAMES)


def set_indexes(action: str) -> dict:
    t0 = time.perf_counter()
    with db.conn() as c:
        c.execute("SELECT pg_advisory_xact_lock(7733)")
        if action == "create":
            for q in QUERIES.values():
                if q["index"]:
                    c.execute(q["index"].replace("CREATE INDEX", "CREATE INDEX IF NOT EXISTS", 1))
            c.execute("ANALYZE samples_naive")
        elif action == "drop":
            for n in INDEX_NAMES:
                c.execute(f"DROP INDEX IF EXISTS {n}")
            c.execute("ANALYZE samples_naive")
        else:
            raise ValueError("action must be create or drop")
    return {"indexed": indexes_present(), "ms": round((time.perf_counter() - t0) * 1000, 1)}


def sizes() -> dict:
    r = db.one("""SELECT pg_size_pretty(pg_relation_size('samples_naive')) AS heap,
                  pg_size_pretty(pg_indexes_size('samples_naive')) AS naive_idx,
                  pg_size_pretty(pg_indexes_size('samples')) AS idx,
                  (SELECT count(*) FROM samples) AS rows""")
    return r
