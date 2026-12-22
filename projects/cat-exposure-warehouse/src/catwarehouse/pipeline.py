"""Run one delivery through `dbt build`; the published warehouse only changes when every check passes."""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import duckdb

from .feeds import DELIVERIES, write_delivery

PROJECT = Path(__file__).parent / "dbt"
CHECKS = {
    "unique_int_policies_policy_id": "Each policy appears once",
    "not_null_int_policies_policy_id": "Every policy has an id",
    "not_null_int_policies_state": "Every policy has a recognised state",
    "not_null_int_policies_insured_value": "Every policy has an insured value",
    "accepted_values_int_policies_peril__EARTHQUAKE__HURRICANE__FLOOD": "Every peril is one we write",
    "unique_int_claims_claim_id": "Each claim appears once",
    "not_null_int_claims_claim_id": "Every claim has an id",
    "relationships_int_claims_policy_id__policy_id__ref_int_policies_": "Every claim matches a policy",
    "claim_loss_date_inside_policy_term": "Loss date is inside the policy term",
    "premium_ties_to_feed_control_totals": "Premium ties to each sender's control total",
}


class Busy(RuntimeError):
    pass


def rows(db: Path, sql: str) -> list[dict]:
    with duckdb.connect(str(db), config={"memory_limit": "48MB", "threads": 1}) as con:
        cur = con.execute(sql)
        names = [c[0] for c in cur.description]
        return [dict(zip(names, r)) for r in cur.fetchall()]


class Warehouse:
    def __init__(self, home: Path):
        self.home = Path(home)
        self.home.mkdir(parents=True, exist_ok=True)
        self.published = self.home / "published.duckdb"
        self.state_file = self.home / "state.json"
        self.lock = threading.Lock()

    def state(self) -> dict:
        if self.state_file.exists():
            return json.loads(self.state_file.read_text())
        return {"published": None, "runs": []}

    def _dbt(self, delivery: str, hold: bool) -> tuple[list[dict], Path, float]:
        feeds = self.home / "feeds" / delivery
        write_delivery(delivery, feeds)
        candidate = self.home / "candidate.duckdb"
        candidate.unlink(missing_ok=True)
        target = self.home / "target"
        (target / "run_results.json").unlink(missing_ok=True)
        env = {**os.environ, "WAREHOUSE_PATH": str(candidate), "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"}
        started = time.monotonic()
        done = subprocess.run(
            [sys.executable, "-m", "dbt.cli.main", "--quiet", "build", "--store-failures",
             "--project-dir", str(PROJECT), "--profiles-dir", str(PROJECT), "--target-path", str(target),
             "--log-path", str(self.home / "logs"),
             "--vars", json.dumps({"feed_dir": str(feeds), "hold_bad_rows": hold})],
            env=env, capture_output=True, text=True, timeout=240, check=False,
        )
        results = target / "run_results.json"
        if not results.exists():
            raise RuntimeError("dbt did not run: " + (done.stdout + done.stderr)[-800:])
        return json.loads(results.read_text())["results"], candidate, time.monotonic() - started

    def load(self, delivery: str, hold: bool = False) -> dict:
        if delivery not in DELIVERIES:
            raise KeyError(delivery)
        if not self.lock.acquire(blocking=False):
            raise Busy("a load is already running")
        try:
            results, candidate, seconds = self._dbt(delivery, hold)
            steps, failures = [], []
            for r in results:
                kind, name = r["unique_id"].split(".")[0], r["unique_id"].split(".")[2]
                steps.append({"kind": kind, "name": name, "status": r["status"]})
                if kind == "test" and r["status"] in ("fail", "error"):
                    sample = []
                    if r.get("relation_name"):
                        sample = rows(candidate, f"select * from {r['relation_name']} limit 5")
                    failures.append({"check": CHECKS.get(name, name), "test": name,
                                     "rows": r.get("failures"), "sample": sample})
            ok = all(s["status"] in ("pass", "success") for s in steps)
            held = []
            if any(s["name"] == "int_rejected_rows" and s["status"] == "success" for s in steps):
                held = rows(candidate, "select record_type, record_id, source_system, reason "
                                       "from main.int_rejected_rows order by record_type desc, record_id")
            state = self.state()
            run = {
                "number": len(state["runs"]) + 1, "delivery": delivery, "label": DELIVERIES[delivery],
                "hold": hold, "published": ok, "seconds": round(seconds, 1),
                "tests_passed": sum(s["kind"] == "test" and s["status"] == "pass" for s in steps),
                "tests_total": sum(s["kind"] == "test" for s in steps),
                "tests_failed": len(failures),
                "models_built": sum(s["kind"] == "model" and s["status"] == "success" for s in steps),
                "models_skipped": sum(s["kind"] == "model" and s["status"] == "skipped" for s in steps),
                "failures": failures, "held": held,
            }
            state["runs"] = (state["runs"] + [run])[-12:]
            if ok:
                shutil.move(candidate, self.published)
                state["published"] = {"run": run["number"], "label": run["label"], "held": len(held) if hold else 0}
            self.state_file.write_text(json.dumps(state, default=str))
            return run
        finally:
            self.lock.release()

    def report(self) -> dict:
        return {
            "peril": rows(self.published, "select * from main.rpt_peril_performance"),
            "zones": rows(self.published, "select * from main.rpt_zone_accumulation"),
        }

    def lineage(self) -> list[dict]:
        manifest = json.loads((self.home / "target" / "manifest.json").read_text())
        nodes = [n for n in manifest["nodes"].values() if n["resource_type"] in ("model", "seed")]
        order = {"stg": 0, "int": 1, "dim": 2, "fct": 3, "rpt": 4}
        out = []
        for n in sorted(nodes, key=lambda n: (order.get(n["name"][:3], -1), n["name"])):
            out.append({"name": n["name"], "description": n["description"],
                        "reads": [d.split(".")[-1] for d in n["depends_on"].get("nodes", [])],
                        "sql": n.get("raw_code") or ""})
        return out

    def reset(self) -> None:
        shutil.rmtree(self.home / "feeds", ignore_errors=True)
        self.state_file.unlink(missing_ok=True)
        self.published.unlink(missing_ok=True)
        self.load("may")
