"""One run = contract check, load to raw tables, SQL models in dependency order, model tests, metrics, alerts."""

from __future__ import annotations

import json
import re
import sqlite3
import time
from collections import Counter
from pathlib import Path

from cfp import data
from cfp.contract import ContractError, parse
from cfp.observe import evaluate

MODELS = Path(__file__).parent / "models"
RAW = {
    "eligibility": ("raw_eligibility", ["member_id", "first_name", "last_name", "birth_date", "effective_date", "term_date", "plan_code"]),
    "claims": ("raw_claims", ["claim_id", "member_id", "service_date", "procedure_code", "billed_amount", "paid_amount", "status"]),
}
REF = re.compile(r"\{\{\s*ref\('([a-z_]+)'\)\s*\}\}")


def load_models() -> dict[str, dict]:
    out = {}
    for p in sorted(MODELS.glob("*.sql")):
        sql = p.read_text()
        out[p.stem] = {"sql": sql, "depends_on": sorted(set(REF.findall(sql)))}
    return out


def order(models: dict[str, dict]) -> list[str]:
    done: list[str] = []
    while len(done) < len(models):
        ready = [m for m in models if m not in done and all(d in done for d in models[m]["depends_on"])]
        if not ready:
            raise RuntimeError("cycle in models")
        done.extend(sorted(ready))
    return done


def tests() -> list[dict]:
    return json.loads((MODELS / "tests.json").read_text())


class Warehouse:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        for table, cols in RAW.values():
            self.db.execute(f"create table {table} ({', '.join(c + ' text' for c in cols)}, feed text)")
        self.runs: list[dict] = []
        self.history = {k: list(v) for k, v in data.HISTORY.items()}

    def build_models(self) -> list[dict]:
        models = load_models()
        built = []
        for name in order(models):
            sql = REF.sub(lambda m: m.group(1), models[name]["sql"])
            self.db.execute(f"drop view if exists {name}")
            self.db.execute(f"create view {name} as {sql}")
            built.append({"model": name, "rows": self.db.execute(f"select count(*) from {name}").fetchone()[0]})
        return built

    def run_tests(self) -> list[dict]:
        results = []
        for t in tests():
            m, c = t["model"], t["column"]
            if t["test"] == "unique":
                q = f"select count(*) from (select {c} from {m} group by {c} having count(*) > 1)"
            elif t["test"] == "not_null":
                q = f"select count(*) from {m} where {c} is null or {c} = ''"
            else:
                tm, tc = t["to"].split(".")
                q = f"select count(*) from {m} where {c} not in (select {tc} from {tm})"
            n = self.db.execute(q).fetchone()[0]
            results.append({**t, "failures": n, "passed": n == 0})
        return results

    def ingest(self, filename: str, feed: str, content: str) -> dict:
        cfg = data.FEEDS[feed]
        t0 = time.perf_counter()
        run = {"file": filename, "feed": feed, "kind": cfg["kind"], "steps": [], "status": "success", "failure": None}
        try:
            parsed = parse(content, cfg)
            run["steps"].append({"step": "contract", "ok": True, "rows": parsed["rows"], "bad": len(parsed["bad"])})
            run["quarantine"] = parsed["bad"][:8]
            if parsed["bad_rate"] > cfg["threshold"]:
                reasons = Counter(b["reason"] for b in parsed["bad"]).most_common(3)
                raise ContractError("bad_rate", {"rows": parsed["rows"], "bad": len(parsed["bad"]), "bad_rate": parsed["bad_rate"], "threshold": cfg["threshold"], "top_reasons": reasons})
        except ContractError as e:
            run["steps"].append({"step": "contract", "ok": False})
            run["rows_seen"] = e.detail.get("rows")
            run.update(status="failed", failure={"code": e.code, "detail": e.detail})
            parsed = None
        metrics = {"rows": (parsed or {}).get("rows", run.get("rows_seen")), "bad_rate": (parsed or {}).get("bad_rate", (run["failure"] or {}).get("detail", {}).get("bad_rate")), "loaded": 0, "tests_failed": 0}
        if parsed and run["status"] == "success":
            table, cols = RAW[cfg["kind"]]
            self.db.execute(f"delete from {table} where feed = ?", (feed,))
            self.db.executemany(f"insert into {table} values ({','.join('?' * (len(cols) + 1))})", [[r.get(c) or None for c in cols] + [feed] for r in parsed["clean"]])
            metrics["loaded"] = len(parsed["clean"])
            run["steps"].append({"step": "load", "ok": True, "table": table, "rows": metrics["loaded"]})
            built = self.build_models()
            run["steps"].append({"step": "models", "ok": True, "built": built})
            results = self.run_tests()
            failed = [r for r in results if not r["passed"]]
            metrics["tests_failed"] = len(failed)
            run["tests"] = results
            run["steps"].append({"step": "tests", "ok": not failed, "failed": len(failed)})
            if failed:
                run.update(status="warning", failure={"code": "model_test", "detail": {"test": failed[0]["test"], "model": failed[0]["model"], "column": failed[0]["column"], "failures": failed[0]["failures"]}})
        metrics["seconds"] = round(time.perf_counter() - t0, 3)
        run["metrics"] = metrics
        run["alerts"] = evaluate(feed, metrics, self.history[feed])
        if run["status"] != "failed" and metrics["rows"] is not None:
            self.history[feed].append(metrics["rows"])
        self.runs.append({k: v for k, v in run.items() if k != "quarantine"} | {"n": len(self.runs) + 1})
        return run

    def mart(self) -> list[dict]:
        cur = self.db.execute("select * from mart_load_summary")
        return [dict(zip([d[0] for d in cur.description], r, strict=True)) for r in cur.fetchall()]
