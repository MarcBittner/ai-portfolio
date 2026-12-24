"""Run the compiled dbt project in DuckDB, one delivery at a time, and publish only a build whose tests pass."""
import json
import os
import subprocess
import tempfile
import threading
from functools import lru_cache
from graphlib import TopologicalSorter
from pathlib import Path

import duckdb

from . import contracts, synth

DBT = Path(__file__).parent / "dbt"
SOURCES = ["patients", "requests", "visits", "claims", "wearable", "model_scores"]
RULES = {"dedupe_visits"}


@lru_cache(maxsize=1)
def manifest() -> dict:
    path = os.environ.get("DBT_MANIFEST")
    if not path:
        out = tempfile.mkdtemp()
        subprocess.run(["dbt", "compile", "--project-dir", str(DBT), "--profiles-dir", str(DBT), "--target-path", out,
                        "--log-path", out], check=True, capture_output=True,
                       env={**os.environ, "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"})
        path = f"{out}/manifest.json"
    return json.loads(Path(path).read_text())


def _short(uid: str) -> str:
    return uid.split(".")[-1]


@lru_cache(maxsize=1)
def graph() -> dict:
    nodes = manifest()["nodes"]
    models = {u: n for u, n in nodes.items() if n["resource_type"] == "model"}
    order = TopologicalSorter({u: [d for d in n["depends_on"]["nodes"] if d in models] for u, n in models.items()})
    tests = [n for n in nodes.values() if n["resource_type"] == "test"]
    return {"models": [models[u] for u in order.static_order()], "tests": sorted(tests, key=lambda t: t["name"])}


def _test_target(test: dict) -> str:
    attached = test.get("attached_node")
    if attached:
        return _short(attached)
    return {"no_double_booked_visit": "stg_visits", "claims_received_after_service": "stg_claims"}.get(
        test["name"], "ml_visit_features")


def _load(db, name: str, rows: list[dict], columns: list[str]):
    cols = ", ".join(f'"{c}" varchar' for c in columns)
    db.execute(f"create table raw.{name} ({cols})")
    if rows:
        payload = json.dumps([{c: None if r.get(c) is None else str(r[c]) for c in columns} for r in rows])
        shape = json.dumps([{c: "VARCHAR" for c in columns}])
        db.execute(f"insert into raw.{name} select unnest(from_json(?, '{shape}'), recursive := true)", [payload])


def build(raw: dict, rules: frozenset):
    """Return the database and the result of every test."""
    db = duckdb.connect(":memory:", config={"threads": 1, "memory_limit": "160MB"})
    db.execute("create schema raw")
    for name in SOURCES:
        _load(db, name, raw[name], list(contracts.load(name)["fields"]))
    _load(db, "rules", [{"rule": r} for r in sorted(rules)], ["rule"])
    for model in graph()["models"]:
        db.execute(f'create table main."{model["name"]}" as {model["compiled_code"]}')
    results = []
    for test in graph()["tests"]:
        failures = db.execute(f"select count(*) from ({test['compiled_code']}) t").fetchone()[0]
        results.append({"name": test["name"], "model": _test_target(test), "failures": failures,
                        "severity": test["config"]["severity"].lower()})
    return db, results


def _downstream(start: str) -> list[str]:
    found = {start}
    for model in graph()["models"]:
        if found & {_short(d) for d in model["depends_on"]["nodes"]}:
            found.add(model["name"])
    return [m["name"] for m in graph()["models"] if m["name"] in found and m["name"] != start]


def _rows(db, sql: str) -> list[dict]:
    cursor = db.execute(sql)
    names = [d[0] for d in cursor.description]
    return [{n: v if isinstance(v, (int, float, str, bool, type(None))) else str(v) for n, v in zip(names, row)}
            for row in cursor.fetchall()]


def _marts(db) -> dict:
    money = "cast({} as double) as {}"
    return {
        "summary": _rows(db, "select count(*) as requests, count(seen_at) as seen, "
                             "round(median(hours_to_care), 1) as median_hours, "
                             "round(100.0 * count(*) filter (where within_48h) / count(*), 1) as pct_within_48h "
                             "from main.fct_time_to_care")[0],
        "by_line": _rows(db, "select service_line, count(*) as requests, count(*) filter (where seen_at is null) "
                             "as waiting, round(median(hours_to_care), 1) as median_hours, "
                             "round(100.0 * count(*) filter (where within_48h) / count(*), 1) as pct_within_48h "
                             "from main.fct_time_to_care group by 1 order by median_hours desc"),
        "by_market": _rows(db, "select market, count(*) as requests, round(median(hours_to_care), 1) as median_hours "
                               "from main.fct_time_to_care group by 1 order by 1"),
        "claims": _rows(db, "select count(*) as claim_lines, cast(sum(amount) filter (where status = 'paid') as double) "
                            "as paid from main.stg_claims")[0],
        "features": _rows(db, "select visit_id, left(patient_key, 8) as patient, cast(as_of as varchar) as as_of, "
                              "prior_visits_90d, resting_hr_7d, "
                              + money.format("claims_known_then", "claims_known_then") + ", "
                              + money.format("claims_known_today", "claims_known_today") + ", followed_up_30d "
                              "from main.ml_visit_features where label_complete and claims_known_then <> "
                              "claims_known_today and resting_hr_7d is not null order by as_of desc, visit_id limit 8"),
        "leak": _rows(db, "select count(*) as visits, count(*) filter (where claims_known_then <> claims_known_today) "
                          "as differ from main.ml_visit_features")[0],
        "scorecard": _rows(db, "select * from main.mart_model_scorecard order by predicted_pct"),
    }


_lock = threading.Lock()


@lru_cache(maxsize=32)
def _run(deliveries: tuple, claims_version: int, rules: frozenset) -> dict:
    published = {s: [] for s in SOURCES}
    seen = {s: set() for s in SOURCES}
    quarantine, steps, good = [], [], None

    batches = [("history", synth.history(), synth.TODAY)] + [(d, *synth.DELIVERIES[d]()) for d in deliveries]
    for label, data, arrived in batches:
        candidate = {s: list(published[s]) for s in SOURCES}
        keys = {s: set(seen[s]) for s in SOURCES}
        delivered = loaded = 0
        rejected = []
        for source in SOURCES:
            contract = contracts.load(source, claims_version if source == "claims" else 1)
            ok, bad = contracts.apply(contract, data[source], arrived, keys[source])
            candidate[source] += ok
            delivered += len(data[source])
            loaded += len(ok)
            rejected += bad
        db, results = build(candidate, rules)
        failed = [r for r in results if r["failures"] and r["severity"] == "error"]
        quarantine += [{**r, "delivery": label} for r in rejected]
        steps.append({"delivery": label, "delivered": delivered, "loaded": loaded, "quarantined": len(rejected),
                      "published": not failed, "failed": [r["name"] for r in failed]})
        alerts_now = [{"delivery": label, "test": r["name"], "model": r["model"], "rows": r["failures"],
                       "blocked": _downstream(r["model"])} for r in failed]
        if not failed:
            published, seen = candidate, keys
            good = (_marts(db), results)
        db.close()
        steps[-1]["alerts"] = alerts_now
    marts, results = good
    last = steps[-1]
    shown = results if last["published"] else [
        {**r, "failures": next((a["rows"] for a in last["alerts"] if a["test"] == r["name"]), r["failures"])}
        for r in results]
    return {"steps": steps, "quarantine": quarantine, "tests": shown, "marts": marts}


def run(deliveries: list[str], claims_version: int = 1, rules: list[str] | None = None) -> dict:
    wanted = tuple(dict.fromkeys(d for d in deliveries if d in synth.DELIVERIES))
    with _lock:
        return _run(wanted, 2 if claims_version == 2 else 1, frozenset(rules or []) & RULES)


def lineage() -> list[dict]:
    meta = manifest()
    sources = [{"name": s["name"], "layer": "source", "description": s["description"], "parents": [], "columns": [],
                "sql": None, "contract": contracts.load(s["name"]) if s["name"] in SOURCES else None}
               for s in sorted(meta["sources"].values(), key=lambda s: s["name"])]
    models = [{"name": m["name"], "layer": "staging" if m["name"].startswith("stg_") else "mart",
               "description": m["description"],
               "parents": sorted({_short(d) for d in m["depends_on"]["nodes"]}),
               "columns": [{"name": c["name"], "description": c["description"]} for c in m["columns"].values()
                           if c["description"]],
               "sql": m["raw_code"], "contract": None} for m in graph()["models"]]
    return sources + models
