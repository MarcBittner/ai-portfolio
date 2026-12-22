import csv
import io
import threading
from functools import cache
from pathlib import Path

import duckdb
import sqlglot

from . import data

SQL_DIR = Path(__file__).parent / "sql"


def bigquery_sql(name: str, **params) -> str:
    text = (SQL_DIR / f"{name}.sql").read_text()
    return text.format(**params) if params else text


def to_duckdb(statement: str) -> list[str]:
    out = []
    for tree in sqlglot.parse(statement, read="bigquery"):
        if tree is None:
            continue
        if isinstance(tree, sqlglot.exp.Create):
            tree.set("properties", None)
        out.append(tree.sql(dialect="duckdb"))
    return out


CHECKS = {
    "columns": "The file has the agreed columns",
    "unreadable": "Every value reads as the agreed type",
    "duplicate_keys": "One row per day, client, campaign and placement",
    "control_totals": "Row count and spend match the supplier's manifest",
    "spend_vs_history": "Spend is within 3x of this supplier's usual day",
}

FIXES = {
    "cents": {"label": "Read spend as cents and divide by 100", "needs": "control_totals"},
    "duplicates": {"label": "Drop rows that are exact copies", "needs": "duplicate_keys"},
    "renamed": {"label": "Map column media_cost to spend", "needs": "columns"},
}


@cache
def _translated(name: str, params: tuple) -> tuple[str, ...]:
    return tuple(to_duckdb(bigquery_sql(name, **dict(params))))


class Desk:
    def __init__(self):
        self.lock = threading.RLock()
        self.reset()

    def reset(self):
        with self.lock:
            self.db = duckdb.connect()
            self.run("schema")
            self.insert("fact_media_delivery", data.history())
            self.files: dict[str, tuple[str, dict]] = {}
            self.fixes: dict[str, list[str]] = {s: [] for s in data.SUPPLIERS}
            self.feeds: dict[str, dict] = {}
            self.log: list[dict] = []
            for supplier, spec in data.SUPPLIERS.items():
                if spec["fault"] != "late":
                    self.files[supplier] = data.delivery(supplier)
                self.process(supplier)

    def insert(self, table: str, rows: list):
        """One multi-row statement: DuckDB's executemany is far slower."""
        row = "(" + ",".join("?" * len(rows[0])) + ")"
        self.db.execute(f"INSERT INTO {table} VALUES {','.join([row] * len(rows))}", [v for r in rows for v in r])

    def run(self, name: str, **params):
        result = None
        for statement in _translated(name, tuple(sorted(params.items()))):
            result = self.db.execute(statement)
        return result

    def rows(self, name: str, **params) -> list[dict]:
        cursor = self.run(name, **params)
        names = [d[0] for d in cursor.description]
        return [dict(zip(names, (_plain(v) for v in row), strict=True)) for row in cursor.fetchall()]

    def warehouse_rows(self, supplier: str) -> int:
        return self.db.execute(
            "SELECT COUNT(*) FROM fact_media_delivery WHERE supplier = ? AND delivery_date = ?",
            [supplier, data.RUN_DATE],
        ).fetchone()[0]

    def process(self, supplier: str) -> dict:
        """Land, stage, check, then merge only if every check passes."""
        with self.lock:
            spec = data.SUPPLIERS[supplier]
            feed = {"supplier": supplier, "name": spec["name"], "due": spec["due"], "arrived": spec["arrived"],
                    "checks": [], "fixes": [FIXES[f]["label"] for f in self.fixes[supplier]], "cleaned": 0,
                    "file_rows": 0, "suggested_fix": None}
            if supplier not in self.files:
                feed.update(status="late", reason=f"No file yet. It was due at {spec['due']}.")
                return self._finish(feed, "waiting for the file")
            text, manifest = self.files[supplier]
            reader = csv.DictReader(io.StringIO(text))
            columns, rows = list(reader.fieldnames or []), list(reader)
            feed["file_rows"] = len(rows)
            if "renamed" in self.fixes[supplier]:
                columns = [c if c != "media_cost" else "spend" for c in columns]
                rows = [{**r, "spend": r.pop("media_cost")} for r in rows]
            missing = [c for c in data.COLUMNS if c not in columns]
            if missing:
                extra = [c for c in columns if c not in data.COLUMNS]
                found = [{"expected_column_missing": m, "column_sent_instead": ", ".join(extra)} for m in missing]
                feed["checks"] = [_check("columns", found, "Python comparison with the feed contract")]
                feed["suggested_fix"] = "renamed" if extra == ["media_cost"] else None
                feed.update(status="held", reason=f"The file has no '{missing[0]}' column.")
                return self._finish(feed, "stopped at the column check, nothing loaded")
            feed["checks"] = [_check("columns", [], "Python comparison with the feed contract")]
            if "duplicates" in self.fixes[supplier]:
                rows = list({tuple(r[c] for c in data.COLUMNS): r for r in rows}.values())
            self.db.execute("CREATE OR REPLACE TABLE raw_delivery (" + ", ".join(f"{c} VARCHAR" for c in data.COLUMNS)
                            + ")")
            self.insert("raw_delivery", [[r[c] for c in data.COLUMNS] for r in rows])
            feed["cleaned"] = sum(1 for r in rows if r["campaign"] != r["campaign"].strip().upper())
            self.run("stage", supplier=supplier)
            if "cents" in self.fixes[supplier]:
                self.db.execute("UPDATE stg_delivery SET spend = spend / 100")
            run_date = data.RUN_DATE.isoformat()
            params = {
                "unreadable": {},
                "duplicate_keys": {},
                "control_totals": {"expected_rows": manifest["rows"], "expected_spend": manifest["spend"]},
                "spend_vs_history": {"supplier": supplier, "run_date": run_date},
            }
            for name, values in params.items():
                found = self.rows(f"check_{name}", **values)
                feed["checks"].append(_check(name, found, bigquery_sql(f"check_{name}", **values)))
            failed = [c for c in feed["checks"] if not c["passed"]]
            if failed:
                ids = {c["id"] for c in failed}
                if "duplicate_keys" in ids:
                    feed["suggested_fix"] = "duplicates"
                elif {"control_totals", "spend_vs_history"} <= ids:
                    ratio = float(next(c for c in failed if c["id"] == "spend_vs_history")["rows"][0]["times_usual"])
                    feed["suggested_fix"] = "cents" if 50 < ratio < 200 else None
                feed.update(status="held", reason=_reason(failed[0]))
                return self._finish(feed, f"held by {len(failed)} check(s), nothing loaded")
            before = self.warehouse_rows(supplier)
            self.run("merge")
            after = self.warehouse_rows(supplier)
            feed.update(status="loaded", reason="All checks passed.")
            return self._finish(feed, f"merged {len(rows)} rows; warehouse rows for today {before} then {after}")

    def _finish(self, feed: dict, message: str) -> dict:
        self.feeds[feed["supplier"]] = feed
        self.log.append({"run": len(self.log) + 1, "feed": feed["name"], "status": feed["status"], "message": message})
        return feed

    def apply_fix(self, supplier: str) -> dict:
        with self.lock:
            fix = self.feeds[supplier]["suggested_fix"]
            if not fix:
                raise ValueError("No fix is proposed for this feed.")
            self.fixes[supplier].append(fix)
            return self.process(supplier)

    def receive(self, supplier: str) -> dict:
        with self.lock:
            if supplier in self.files:
                raise ValueError("The file has already arrived.")
            self.files[supplier] = data.delivery(supplier)
            feed = self.process(supplier)
            feed["arrived"] = "08:05"
            return feed

    def supplier_note(self, supplier: str) -> str:
        with self.lock:
            feed = self.feeds[supplier]
            name, day = feed["name"], data.RUN_DATE.isoformat()
            if feed["status"] == "late":
                return (f"Subject: {name} file for {day} has not arrived\n\nIt was due at {feed['due']}. "
                        "Please send it, or tell us when to expect it.")
            if feed["status"] == "loaded" and not feed["fixes"]:
                raise ValueError("Nothing to report: the file passed as sent.")
            lines = [f"Subject: {name} file for {day} needs a correction", ""]
            text, manifest = self.files[supplier]
            fault = data.SUPPLIERS[supplier]["fault"]
            found = {
                "cents": "Spend appears to be in cents. The contract is currency units.",
                "duplicates": "Some rows were sent twice.",
                "renamed": "The column 'spend' was sent as 'media_cost'.",
            }
            lines.append(found.get(fault, "The file failed our delivery checks."))
            if feed["status"] == "held":
                lines.append(f"What our check found: {feed['reason']}")
            lines.append(f"Your manifest states {manifest['rows']} rows and {manifest['spend']} spend; the file has "
                         f"{len(text.splitlines()) - 1} data rows.")
            lines.append("Please correct the export for tomorrow's run.")
            return "\n".join(lines)


def _plain(value):
    if value is None or isinstance(value, (int, float, str)):
        return value
    return str(value)


def _check(check_id: str, found: list[dict], sql: str) -> dict:
    return {"id": check_id, "label": CHECKS[check_id], "passed": not found, "rows": found[:8],
            "row_count": len(found), "sql": sql.strip()}


def _reason(check: dict) -> str:
    first = check["rows"][0]
    if check["id"] == "duplicate_keys":
        return f"{check['row_count']} keys appear more than once."
    if check["id"] == "control_totals":
        if first["rows_in_file"] != first["rows_on_manifest"]:
            return f"{first['rows_in_file']} rows received, manifest says {first['rows_on_manifest']}."
        return f"Spend is {float(first['spend_in_file']):,.2f}, manifest says {float(first['spend_on_manifest']):,.2f}."
    if check["id"] == "unreadable":
        return f"{check['row_count']} rows have values that cannot be read."
    return f"Spend is {first['times_usual']}x a usual day."
