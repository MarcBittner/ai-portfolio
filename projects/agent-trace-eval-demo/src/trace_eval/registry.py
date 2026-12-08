"""SQLite registry: the eval dataset and the stored runs. Rebuilt from the golden set on every start."""

import json
import sqlite3
from threading import Lock

from trace_eval.agents import BASELINE
from trace_eval.data import build_pool, golden
from trace_eval.evaluate import evaluate, run_with_gate
from trace_eval.judges import require_calibrated


class Registry:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = Lock()
        self.db.executescript(
            "create table cases(seq integer primary key autoincrement, id text unique, body text);"
            "create table runs(id integer primary key autoincrement, candidate text, judge text,"
            " dataset_hash text, report text);"
        )
        self.pool = build_pool()
        for c in golden(self.pool):
            self._insert(c)
        self.record(BASELINE, "rule-judge")

    def _insert(self, case: dict) -> bool:
        cur = self.db.execute(
            "insert or ignore into cases(id, body) values (?, ?)", (case["id"], json.dumps(case))
        )
        self.db.commit()
        return cur.rowcount > 0

    def cases(self) -> list[dict]:
        return [json.loads(r[0]) for r in self.db.execute("select body from cases order by seq")]

    def add_pattern(self, mode: str, case_ids: list[str]) -> list[str]:
        added = []
        by_id = {c["id"]: c for c in self.pool}
        with self.lock:
            for cid in case_ids:
                if self._insert({**by_id[cid], "origin": f"pattern:{mode}"}):
                    added.append(cid)
        return added

    def record(self, candidate: str, judge: str) -> dict:
        require_calibrated(judge)
        with self.lock:
            report = run_with_gate(self.cases(), candidate, judge)
            cur = self.db.execute(
                "insert into runs(candidate, judge, dataset_hash, report) values (?,?,?,?)",
                (candidate, judge, report["dataset_hash"], json.dumps(report)),
            )
            self.db.commit()
        report["run_id"] = cur.lastrowid
        return report

    def get(self, run_id: int) -> dict | None:
        r = self.db.execute("select report from runs where id=?", (run_id,)).fetchone()
        return {**json.loads(r[0]), "run_id": run_id} if r else None

    def list_runs(self) -> list[dict]:
        rows = self.db.execute("select id, report from runs order by id").fetchall()
        out = []
        for rid, body in rows:
            r = json.loads(body)
            out.append(
                {
                    "run_id": rid,
                    "candidate": r["candidate"],
                    "n": r["n"],
                    "pass_rate": r["pass_rate"],
                    "gate_passed": r["gate"]["passed"],
                    "dataset_hash": r["dataset_hash"],
                }
            )
        return out

    def verify(self, run_id: int) -> dict | None:
        stored = self.get(run_id)
        if not stored:
            return None
        cases = [c for c in self.cases() if c["id"] in {r["case_id"] for r in stored["results"]}]
        fresh = evaluate(cases, stored["candidate"], stored["judge"])
        same = fresh["dataset_hash"] == stored["dataset_hash"] and fresh["results"] == stored["results"]
        return {
            "run_id": run_id,
            "reproduced": same,
            "dataset_hash": stored["dataset_hash"],
            "pass_rate": fresh["pass_rate"],
            "stored_pass_rate": stored["pass_rate"],
        }
