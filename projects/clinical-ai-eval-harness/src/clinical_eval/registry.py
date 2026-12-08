"""Auditable run registry: SQLite, append-only, each row hash-chained to the one before."""

import hashlib
import json
import sqlite3
import threading
import time
from dataclasses import asdict

from clinical_eval.data import Case, build_dataset, dataset_hash
from clinical_eval.decue import strip_cues
from clinical_eval.evaluate import deterministic_view, run_with_gate

GENESIS = "0" * 64


def _digest(prev: str, config: dict, report: dict) -> str:
    blob = json.dumps({"prev": prev, "config": config, "report": deterministic_view(report)},
                      sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()


class Registry:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.Lock()
        self.db.executescript(
            """
            create table if not exists runs (
              id integer primary key autoincrement, created real, candidate text, judge text,
              decue integer, dataset_hash text, report text, prev_hash text, hash text);
            create table if not exists extra_cases (
              id text primary key, cluster text, source text, body text);
            """
        )

    def cases(self) -> list[Case]:
        rows = self.db.execute("select body from extra_cases order by rowid").fetchall()
        return build_dataset([json.loads(r[0]) for r in rows])

    def record(self, candidate: str, judge: str, decue: bool) -> dict:
        with self.lock:
            cases = self.cases()
            report = run_with_gate(cases, candidate, judge, decue)
            last = self.db.execute("select hash from runs order by id desc limit 1").fetchone()
            prev = last[0] if last else GENESIS
            config = {"candidate": candidate, "judge": judge, "decue": decue}
            dh = dataset_hash(cases)
            digest = _digest(prev, {**config, "dataset": dh}, report)
            cur = self.db.execute(
                "insert into runs (created, candidate, judge, decue, dataset_hash, report, prev_hash, hash)"
                " values (?,?,?,?,?,?,?,?)",
                (time.time(), candidate, judge, int(decue), dh, json.dumps(report), prev, digest),
            )
            self.db.commit()
            return {"run_id": cur.lastrowid, "hash": digest, "prev_hash": prev, "dataset_hash": dh, **report}

    def list_runs(self) -> list[dict]:
        rows = self.db.execute(
            "select id, candidate, judge, decue, dataset_hash, report, hash from runs order by id desc"
        ).fetchall()
        out = []
        for i, cand, judge, decue, dh, rep, h in rows:
            r = json.loads(rep)
            out.append({"run_id": i, "candidate": cand, "judge": judge, "decue": bool(decue),
                        "score": r["overall"]["score"], "gate_passed": r["gate"]["passed"],
                        "dataset_hash": dh[:12], "hash": h[:16]})
        return out

    def get(self, run_id: int) -> dict | None:
        row = self.db.execute(
            "select id, report, hash, prev_hash, dataset_hash from runs where id=?", (run_id,)
        ).fetchone()
        if not row:
            return None
        return {"run_id": row[0], "hash": row[2], "prev_hash": row[3], "dataset_hash": row[4],
                **json.loads(row[1])}

    def verify(self, run_id: int) -> dict | None:
        """Re-run the stored configuration on the dataset it was run on and compare reports."""
        row = self.db.execute(
            "select candidate, judge, decue, report, hash, prev_hash, dataset_hash from runs where id=?",
            (run_id,),
        ).fetchone()
        if not row:
            return None
        cand, judge, decue, rep, h, prev, dh = row
        stored = json.loads(rep)
        n_extra = stored["n"] - len(build_dataset())
        extra = [json.loads(r[0]) for r in self.db.execute(
            "select body from extra_cases order by rowid limit ?", (n_extra,))]
        cases = build_dataset(extra)
        again = run_with_gate(cases, cand, judge, bool(decue))
        same = deterministic_view(again) == deterministic_view(stored)
        chain_ok = _digest(prev, {"candidate": cand, "judge": judge, "decue": bool(decue),
                                  "dataset": dataset_hash(cases)}, stored) == h
        return {"run_id": run_id, "reproduced": same, "hash_matches": chain_ok,
                "dataset_hash": dataset_hash(cases) == dh}

    def verify_chain(self) -> dict:
        prev, bad = GENESIS, []
        for i, cand, judge, decue, dh, rep, p, h in self.db.execute(
            "select id, candidate, judge, decue, dataset_hash, report, prev_hash, hash from runs order by id"
        ):
            ok = p == prev and _digest(p, {"candidate": cand, "judge": judge, "decue": bool(decue),
                                           "dataset": dh}, json.loads(rep)) == h
            if not ok:
                bad.append(i)
            prev = h
        return {"ok": not bad, "broken_at": bad}

    def add_regression_cases(self, report: dict, mode: str) -> list[dict]:
        cluster = next((c for c in report["clusters"] if c["mode"] == mode), None)
        if not cluster:
            raise KeyError(mode)
        by_id = {c.id: c for c in self.cases()}
        added = []
        with self.lock:
            for cid in cluster["cases"]:
                src = by_id[cid]
                new_id = f"reg-{mode}-{cid}"
                if self.db.execute("select 1 from extra_cases where id=?", (new_id,)).fetchone():
                    continue
                body = asdict(src) | {
                    "id": new_id, "slice": "regression", "note": strip_cues(src.note),
                    "traits": [mode, "regression", f"from:{cid}"],
                }
                self.db.execute("insert into extra_cases values (?,?,?,?)",
                                (new_id, mode, cid, json.dumps(body)))
                added.append({"id": new_id, "source": cid, "mode": mode})
            self.db.commit()
        return added
