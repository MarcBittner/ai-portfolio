"""Runs one night's files through landing, staging, the star schema, checks and reconciliation."""
import csv
import io
import json
import re
from functools import lru_cache
from pathlib import Path

import duckdb

from . import mapping, sources

SQL = Path(__file__).parent / "sql"
EXPECTED = sources.HEADER


class LoadError(Exception):
    pass


def sql_files():
    return {p.name: p.read_text() for p in sorted(SQL.glob("*.sql"))}


def checks():
    parts = re.split(r"^-- name: (\w+) \| (.+)$", sql_files()["05_checks.sql"], flags=re.MULTILINE)
    return [(parts[i], parts[i + 1], parts[i + 2].strip().rstrip(";")) for i in range(1, len(parts), 3)]


def _rows(con, query):
    cur = con.execute(query)
    cols = [d[0] for d in cur.description]
    return [{c: v if isinstance(v, (int, str)) or v is None else float(v) for c, v in zip(cols, r)}
            for r in cur.fetchall()]


def _insert(con, table, columns, rows):
    con.execute(f"CREATE TABLE {table} ({columns})")
    con.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' * len(rows[0]))})", rows)


def _land(con, night, rules):
    reader = csv.reader(io.StringIO(sources.erp_csv(night)))
    header = next(reader)
    if rules["read_net_amount"]:
        header = ["amount" if h == "net_amount" else h for h in header]
    missing = [c for c in EXPECTED if c not in header]
    if missing:
        extra = [c for c in header if c not in EXPECTED]
        raise LoadError(f"ERP export is missing column {', '.join(missing)}; "
                        f"it has {', '.join(extra) or 'no new column'} instead")
    rows = [[dict(zip(header, r))[c] for c in EXPECTED] for r in reader]
    _insert(con, "landing_erp", ", ".join(f"{c} VARCHAR" for c in EXPECTED), rows)
    accounts = json.loads(sources.crm_json(night))["accounts"]
    _insert(con, "landing_crm", "account_id VARCHAR, name VARCHAR, industry VARCHAR, region VARCHAR",
            [list(a.values()) for a in accounts])
    _insert(con, "landing_ledger", "month VARCHAR, amount DECIMAL(12, 2)",
            [list(t) for t in sources.ledger_totals(night)])
    return len(rows)


def _note(night, result):
    label = next(n["label"] for n in sources.NIGHTS if n["id"] == night)
    lines = [f"Load blocked: {label}."]
    if result["error"]:
        lines.append(f"Stopped while reading the file: {result['error']}.")
    for c in result["checks"]:
        if c["status"] == "fail":
            lines.append(f"Check failed: {c['title']} ({c['count']} rows).")
    for m in result["reconciliation"]:
        if m["difference"]:
            lines.append(f"{m['month']}: warehouse {m['warehouse']:,.2f}, ledger {m['ledger']:,.2f}, "
                         f"difference {m['difference']:+,.2f}.")
    lines.append("The report still shows the last good load. Please confirm the cause with the ERP owner.")
    return "\n".join(lines)


@lru_cache(maxsize=128)
def _run(night, flags):
    rules = dict(zip(mapping.RULES, flags))
    con = duckdb.connect(":memory:", config={"threads": 1, "memory_limit": "128MB"})
    result = {"night": night, "error": None, "rows_delivered": 0, "rows_loaded": 0, "checks": [],
              "reconciliation": [], "report": []}
    steps = []
    try:
        result["rows_delivered"] = _land(con, night, rules)
        steps.append(("Read files", "ok"))
        con.execute("CREATE TABLE load_rules AS SELECT ? AS newest_copy_only, ? AS credits_subtract, "
                    "? AS keep_unknown_customers",
                    [rules["newest_copy_only"], rules["credits_subtract"], rules["keep_unknown_customers"]])
        files = sql_files()
        for name, label in (("01_stage.sql", "Stage"), ("02_dimensions.sql", "Dimensions"),
                            ("03_fact.sql", "Sales fact")):
            con.execute(files[name])
            steps.append((label, "ok"))
        result["rows_loaded"] = con.execute("SELECT COUNT(*) FROM fact_invoice_line").fetchone()[0]
        for key, title, query in checks():
            rows = _rows(con, query)
            status = "pass" if not rows else "warn" if key == "known_customer" else "fail"
            result["checks"].append({"id": key, "title": title, "status": status, "count": len(rows),
                                     "rows": rows[:12], "sql": query})
        result["reconciliation"] = _rows(con, files["04_reconcile.sql"].strip().rstrip(";"))
        result["report"] = _rows(con, files["06_report.sql"].strip().rstrip(";"))
    except LoadError as e:
        result["error"] = str(e)
        steps.append(("Read files", "failed"))
    finally:
        con.close()
    result["steps"] = [{"step": s, "status": t} for s, t in steps]
    result["published"] = not result["error"] and not any(c["status"] == "fail" for c in result["checks"]) \
        and not any(m["difference"] for m in result["reconciliation"])
    result["note"] = None if result["published"] else _note(night, result)
    return result


def run(night, rules=()):
    if night not in {n["id"] for n in sources.NIGHTS}:
        raise KeyError(night)
    on = set(rules)
    result = dict(_run(night, tuple(k in on for k in mapping.RULES)))
    if not result["published"]:
        last = _run("mon", (False,) * len(mapping.RULES))
        result["report"] = last["report"]
    return result
