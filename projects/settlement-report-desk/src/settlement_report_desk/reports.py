import threading
import time

from . import db

BASES = ("posted", "authorized")

PROBES = {
    "name": "Cedar Payroll Card",
    "always-true": "' OR '1'='1",
    "other-partner": "x' OR p.program_name LIKE '%Health%",
}


def summary(basis: str) -> dict:
    with db.connect() as c:
        rows = c.execute("SELECT * FROM bi.tie_out(%s) ORDER BY settle_date, program_key", (basis,)).fetchall()
        reasons = c.execute(
            "SELECT program_key, settle_date, reason, count(*) AS lines, sum(effect_cents)::bigint AS cents "
            "FROM bi.line_issues(%s) GROUP BY 1, 2, 3 ORDER BY 3", (basis,)).fetchall()
    by_day: dict = {}
    for r in reasons:
        by_day.setdefault((r["program_key"], r["settle_date"]), []).append(r)
    breaks = []
    for row in rows:
        if row["ties"]:
            continue
        found = by_day.get((row["program_key"], row["settle_date"]), [])
        row["reasons"] = [{"reason": r["reason"], "lines": r["lines"]} for r in found]
        row["unexplained_cents"] = row["diff_cents"] - sum(r["cents"] for r in found)
        breaks.append(row)
    return {
        "basis": basis,
        "program_days": len(rows),
        "tied": len(rows) - len(breaks),
        "gross_diff_cents": sum(abs(b["diff_cents"]) for b in breaks),
        "unexplained_cents": sum(abs(b["unexplained_cents"]) for b in breaks),
        "breaks": breaks,
    }


def lines(basis: str, program_key: int, day: str) -> list[dict]:
    with db.connect() as c:
        return c.execute(
            "SELECT processor_ref, reason, effect_cents FROM bi.line_issues(%s) "
            "WHERE program_key = %s AND settle_date = %s ORDER BY reason, processor_ref", (basis, program_key, day)).fetchall()


_tune_lock = threading.Lock()
_tune_cache: tuple[float, dict] | None = None


def _timed(c, view: str) -> dict:
    plan = [r["QUERY PLAN"] for r in c.execute(f"EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF) SELECT * FROM bi.{view}").fetchall()]
    ms = float(next(p for p in plan if p.startswith("Execution Time")).split()[2])
    digest = c.execute(
        f"SELECT count(*) AS rows, md5(string_agg(concat_ws('|', program_name, date_key, txns, net_cents), ',' "
        f"ORDER BY program_name, date_key)) AS digest FROM bi.{view}").fetchone()
    return {"ms": ms, "rows": digest["rows"], "digest": digest["digest"], "plan": plan[:14]}


def tune() -> dict:
    """Runs both versions for real; the result is reused for a minute so clicks cannot pile up load."""
    global _tune_cache
    with _tune_lock:
        if _tune_cache and time.monotonic() - _tune_cache[0] < 60:
            return _tune_cache[1]
        with db.connect() as c:
            c.execute("SET statement_timeout = '90s'")
            before = _timed(c, "program_day_legacy")
            after = _timed(c, "program_day_tuned")
        result = {"before": before, "after": after, "same_result": before["digest"] == after["digest"]}
        _tune_cache = (time.monotonic(), result)
        return result


def probe(probe_id: str) -> dict:
    value = PROBES[probe_id]
    out = {"input": value}
    with db.connect() as c:
        c.read_only = True
        for key, fn in (("before", "program_total_legacy"), ("after", "program_total")):
            with c.transaction():
                c.execute("SET LOCAL ROLE report_reader")
                c.execute("SET LOCAL statement_timeout = '10s'")
                out[key] = c.execute(f"SELECT * FROM bi.{fn}(%s)", (value,)).fetchall()
    return out


def change_request() -> dict:
    posted, authorized = summary("posted"), summary("authorized")
    with db.connect() as c:
        totals = c.execute(
            "SELECT (SELECT sum(ledger_cents) FROM bi.tie_out('posted')) AS posted, "
            "(SELECT sum(ledger_cents) FROM bi.tie_out('authorized')) AS authorized").fetchone()

    def count(s: dict, reason: str) -> int:
        return sum(1 for b in s["breaks"] if any(r["reason"] == reason for r in b["reasons"]))

    late, late_after = count(posted, "Posted on a different day"), count(authorized, "Posted on a different day")
    kept = ("Loaded twice", "Missing from ledger")
    checks = [
        {"check": "No program-day breaks because of the posting day",
         "observed": f"{late} before, {late_after} after", "passed": late_after == 0},
        {"check": "Total net amount across all days is unchanged",
         "observed": f"{totals['posted']} and {totals['authorized']} cents", "passed": totals["posted"] == totals["authorized"]},
        {"check": "Duplicate loads and missing reversals are still reported",
         "observed": ", ".join(f"{count(authorized, r)} {r.lower()}" for r in kept),
         "passed": all(count(authorized, r) == count(posted, r) > 0 for r in kept)},
        {"check": "Each remaining difference is accounted for by listed lines",
         "observed": f"{authorized['unexplained_cents']} cents unexplained", "passed": authorized["unexplained_cents"] == 0},
    ]
    return {"checks": checks, "breaks_before": len(posted["breaks"]), "breaks_after": len(authorized["breaks"])}


MEASURES = [
    ("Net settlement", "SELECT sum(amount_cents) / 100.0 FROM bi.fact_card_txn", "money",
     "Net Settlement = DIVIDE(SUM(fact_card_txn[amount_cents]), 100)"),
    ("Processor file net", "SELECT sum(amount_cents) / 100.0 FROM bi.processor_file_line", "money",
     "Processor Net = DIVIDE(SUM(processor_file_line[amount_cents]), 100)"),
    ("Ledger minus file",
     "SELECT ((SELECT sum(amount_cents) FROM bi.fact_card_txn) - (SELECT sum(amount_cents) FROM bi.processor_file_line)) / 100.0",
     "money", "Ledger Minus File = [Net Settlement] - [Processor Net]"),
    ("Reversal share", "SELECT 100.0 * count(*) FILTER (WHERE amount_cents < 0) / count(*) FROM bi.fact_card_txn", "percent",
     "Reversal Share = DIVIDE(COUNTROWS(FILTER(fact_card_txn, fact_card_txn[amount_cents] < 0)), COUNTROWS(fact_card_txn))"),
]


def model() -> dict:
    tables = [
        ("fact_card_txn", "One row per ledger posting"),
        ("processor_file_line", "One row per line the card processor sent"),
        ("dim_program", "Partner card programs"),
        ("dim_category", "Merchant categories"),
        ("dim_date", "Calendar"),
    ]
    with db.connect() as c:
        counted = [{"table": t, "grain": g, "rows": c.execute(f"SELECT count(*) AS n FROM bi.{t}").fetchone()["n"]} for t, g in tables]
        measures = [{"name": n, "kind": k, "value": float(next(iter(c.execute(sql).fetchone().values()))), "sql": sql, "dax": dax}
                    for n, sql, k, dax in MEASURES]
    return {"tables": counted, "measures": measures}
