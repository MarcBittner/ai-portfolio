"""Experiment tracking: every run is stored with its config, dataset snapshot and report hash, and can be
re-run from the snapshot to prove it reproduces. Regression cases added from failure clusters persist here."""

import json
import sqlite3
import threading
import time

from evalarch.generate import build_dataset, dataset_hash
from evalarch.harness import report_hash, run_gated


class Registry:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        self.db.executescript(
            """
            create table if not exists runs (
              id integer primary key autoincrement, created real, candidate text, judge text, seed integer,
              dataset_hash text, cases text, report text, hash text);
            create table if not exists regression_cases (id text primary key, cluster text, body text);
            """
        )

    def dataset(self, seed: int) -> list[dict]:
        extra = [json.loads(r[0]) for r in self.db.execute("select body from regression_cases order by rowid")]
        return build_dataset(seed) + extra

    def record(self, candidate: str, judge: str, seed: int) -> dict:
        with self.lock:
            cases = self.dataset(seed)
            report = run_gated(candidate, cases, judge)
            digest = report_hash(report)
            cur = self.db.execute(
                "insert into runs (created, candidate, judge, seed, dataset_hash, cases, report, hash) values (?,?,?,?,?,?,?,?)",
                (time.time(), candidate, judge, seed, report["dataset_hash"], json.dumps(cases), json.dumps(report), digest),
            )
            self.db.commit()
        return {"run_id": cur.lastrowid, "seed": seed, "hash": digest, **report}

    def get(self, run_id: int) -> dict | None:
        row = self.db.execute("select seed, report, hash from runs where id=?", (run_id,)).fetchone()
        if not row:
            return None
        return {"run_id": run_id, "seed": row[0], "hash": row[2], **json.loads(row[1])}

    def list_runs(self) -> list[dict]:
        rows = self.db.execute("select id, candidate, judge, seed, report, hash from runs order by id desc limit 50").fetchall()
        out = []
        for i, cand, judge, seed, rep, h in rows:
            r = json.loads(rep)
            out.append({"run_id": i, "candidate": cand, "judge": judge, "seed": seed, "pass_rate": r["overall"]["rate"],
                        "gate_passed": r["gate"]["passed"], "failing_slices": r["gate"]["failing_slices"],
                        "dataset_hash": r["dataset_hash"][:12], "hash": h[:16]})
        return out

    def verify(self, run_id: int) -> dict | None:
        row = self.db.execute("select candidate, judge, cases, hash, dataset_hash from runs where id=?", (run_id,)).fetchone()
        if not row:
            return None
        cand, judge, cases_json, stored, dh = row
        cases = json.loads(cases_json)
        again = report_hash(run_gated(cand, cases, judge))
        return {"run_id": run_id, "reproduced": again == stored and dataset_hash(cases) == dh, "stored_hash": stored[:16], "rerun_hash": again[:16]}

    def add_cluster(self, run_id: int, key: str) -> list[str] | None:
        rep = self.get(run_id)
        if rep is None:
            return None
        added = []
        with self.lock:
            for c in rep["clusters"]:
                if c["key"] != key:
                    continue
                for r in rep["cases"]:
                    if r["id"] in c["cases"]:
                        cid = "reg-" + r["id"]
                        body = {"id": cid, "slice": "regression", "kind": r["kind"], "input": r["input"], "expected": r["expected"],
                                "meta": {"from": r["id"], "cluster": key}}
                        cur = self.db.execute("insert or ignore into regression_cases (id, cluster, body) values (?,?,?)",
                                              (cid, key, json.dumps(body)))
                        if cur.rowcount:
                            added.append(cid)
            self.db.commit()
        return added
