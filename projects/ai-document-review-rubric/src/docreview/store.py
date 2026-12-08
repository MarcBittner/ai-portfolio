"""SQLite run registry and the test cases added from failure clusters."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from collections import Counter, defaultdict

from .data import load_cases, render


def _db() -> sqlite3.Connection:
    con = sqlite3.connect(os.environ.get("DB_PATH", "/tmp/docreview.db"))
    con.execute("create table if not exists runs (id integer primary key, ts real, "
                "candidate text, kappa real, passed integer)")
    con.execute("create table if not exists extra_cases (id text primary key, slice text, "
                "text text, defects text, verdict text, cluster text, ts real)")
    return con


def extra_cases() -> list[dict]:
    with _db() as con:
        rows = con.execute("select id, slice, text, defects, verdict, cluster from extra_cases "
                           "order by ts, id").fetchall()
    return [{"id": r[0], "slice": r[1], "text": r[2], "defects": json.loads(r[3]),
             "verdict": r[4], "cluster": r[5], "borderline": False, "regression": True}
            for r in rows]


def all_cases() -> list[dict]:
    return load_cases() + extra_cases()


def record_run(candidate: str, kappa: float, passed: bool) -> None:
    with _db() as con:
        con.execute("insert into runs (ts, candidate, kappa, passed) values (?,?,?,?)",
                    (time.time(), candidate, kappa, int(passed)))


def recent_runs(limit: int = 10) -> list[dict]:
    with _db() as con:
        rows = con.execute("select ts, candidate, kappa, passed from runs order by id desc limit ?",
                           (limit,)).fetchall()
    return [{"ts": r[0], "candidate": r[1], "kappa": r[2], "passed": bool(r[3])} for r in rows]


def clusters(failures: list[dict]) -> list[dict]:
    groups: dict[str, dict] = defaultdict(lambda: {"cases": [], "slices": Counter()})
    for f in failures:
        for d in f["missed"]:
            g = groups[f"missed:{d}"]
            g["cases"].append(f["id"])
            g["slices"][f["slice"]] += 1
        for d in f["false_alarms"]:
            g = groups[f"false_alarm:{d}"]
            g["cases"].append(f["id"])
            g["slices"][f["slice"]] += 1
    have = {c["cluster"] for c in extra_cases()}
    out = []
    for key, g in sorted(groups.items(), key=lambda kv: (-len(kv[1]["cases"]), kv[0])):
        kind, defect = key.split(":")
        out.append({"key": key, "kind": kind, "defect": defect, "count": len(g["cases"]),
                    "cases": g["cases"], "slices": dict(g["slices"]), "added": key in have})
    return out


def add_cluster_case(cluster: dict) -> dict:
    existing = extra_cases()
    slice_ = max(cluster["slices"], key=cluster["slices"].get)
    n = len(existing) + 1
    kind, defect = cluster["kind"], cluster["defect"]
    defects = [defect] if kind == "missed" else []
    text = render(slice_, defects, seed=9000 + n, borderline=kind == "false_alarm", i=n)
    case = {"id": f"reg-{n:02d}", "slice": slice_, "text": text, "defects": defects,
            "verdict": "revise" if defects else "accept", "cluster": cluster["key"]}
    with _db() as con:
        con.execute("insert or ignore into extra_cases values (?,?,?,?,?,?,?)",
                    (case["id"], slice_, text, json.dumps(defects), case["verdict"],
                     cluster["key"], time.time()))
    return case
