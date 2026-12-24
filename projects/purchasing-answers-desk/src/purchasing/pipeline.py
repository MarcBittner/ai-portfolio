"""Load the feeds, build the dbt models, run the dbt tests, publish only if every test passes."""
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import duckdb

from . import data

DBT_DIR = Path(os.environ.get("DBT_DIR") or Path(__file__).resolve().parents[2] / "dbt")
CHECKS = [
    ("feeds_are_fresh", "Freshness", "Every feed loaded in the last 24 hours"),
    ("unique_stg_orders_po_id", "Duplicates", "Each purchase order appears once"),
    ("not_null_stg_orders_po_id", "Complete", "Every line has a purchase order number"),
    ("accepted_values_stg_orders_status", "Known values", "Order status is one we know"),
    ("accepted_values_stg_catalog_category", "Known values", "Product category is one we know"),
    ("prices_match_the_catalog", "Prices", "List prices are in line with prices paid"),
    ("invoices_cover_recent_orders", "Coverage", "Recent orders have invoices"),
    ("not_null_fct_purchases_lab", "Complete", "Every purchase belongs to a customer lab"),
]


def db_path():
    return Path(os.environ.get("PURCHASING_DB", "/tmp/purchasing/warehouse.duckdb"))


def manifest():
    """The dbt manifest holds the compiled SQL. The image builds it; a fresh checkout compiles it here."""
    path = DBT_DIR / "target" / "manifest.json"
    if not path.exists():
        db_path().parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([sys.executable, "-m", "dbt.cli.main", "compile", "--project-dir", str(DBT_DIR),
                        "--profiles-dir", str(DBT_DIR)], check=True, stdout=subprocess.DEVNULL)
    return json.loads(path.read_text())["nodes"]


class Warehouse:
    def __init__(self):
        nodes = manifest()
        models = {k: n for k, n in nodes.items() if n["resource_type"] == "model"}
        self.models, done = [], set()
        while len(self.models) < len(models):
            for key, node in models.items():
                if key not in done and all(d in done for d in node["depends_on"]["nodes"] if d in models):
                    self.models.append(node)
                    done.add(key)
        self.tests = {}
        for node in nodes.values():
            if node["resource_type"] == "test":
                name = next((c for c, _, _ in CHECKS if node["name"] == c or node["name"].startswith(c + "_")), None)
                if name is None:
                    raise RuntimeError(f"dbt test without a plain-language label: {node['name']}")
                self.tests[name] = node["compiled_code"]
        db_path().parent.mkdir(parents=True, exist_ok=True)
        for stale in db_path().parent.glob(db_path().name + "*"):
            stale.unlink()
        self.con = duckdb.connect(str(db_path()), config={"threads": 1, "memory_limit": "120MB"})
        self.lock = threading.RLock()
        self.published_at = None
        self.first_load = self.run("normal")

    def run(self, feed):
        with self.lock:
            start = time.perf_counter()
            data.load(self.con, feed)
            for node in self.models:
                self.con.execute(f"create or replace table {node['relation_name']} as {node['compiled_code']}")
            checks = []
            for name, kind, label in CHECKS:
                sql = self.tests[name].strip().rstrip(";")
                bad = self.con.execute(f"select count(*) from (\n{sql}\n)").fetchone()[0]
                checks.append({"test": name, "kind": kind, "label": label, "failing": bad, "passed": bad == 0})
            passed = all(c["passed"] for c in checks)
            if passed:
                self.con.execute("create schema if not exists published")
                self.con.execute("create or replace table published.purchases as select * from main.fct_purchases")
                self.con.execute(
                    "create or replace table published.tickets as select t.ticket_id, t.po_id, t.opened, a.lab, "
                    "s.supplier, t.topic, t.note from raw.tickets t join raw.accounts a using (lab_id) "
                    "join raw.suppliers s using (supplier_id)")
                self.published_at = f"{data.TODAY} 07:00"
            return {
                "feed": feed, "feed_label": data.FEEDS[feed], "published": passed, "checks": checks,
                "published_at": self.published_at, "seconds": round(time.perf_counter() - start, 2),
            }

    def rows(self, sql, params=()):
        with self.lock:
            return self.con.execute(sql, list(params)).fetchall()
