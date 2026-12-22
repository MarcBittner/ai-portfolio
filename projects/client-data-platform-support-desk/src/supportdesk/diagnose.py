"""Finds the cause from the failed run and the data, and proposes one control-table change."""
from __future__ import annotations

from difflib import get_close_matches

from .clients import YESTERDAY
from .etl import COLUMNS, pipeline, source_truth


def diagnose(client: dict, meta: dict) -> dict | None:
    run = pipeline(client, meta)
    if all(c["ok"] for c in run["checks"]):
        return None
    db = run["db"]
    today = client["day2"]
    if run["error"]:
        unknown = [c for c in today[0] if c not in COLUMNS]
        match = get_close_matches(meta["store_columns"][0], unknown, n=1, cutoff=0.5)
        if not match:
            return None
        return _finding(
            "The source renamed a column",
            [run["error"], f"'{match[0]}' is new in today's file and closest to '{meta['store_columns'][0]}'"],
            "store_columns", meta["store_columns"] + match,
            "Accept both names, so older files still load on a re-run.")
    dupes = [r[0] for r in db.execute("SELECT order_line_id FROM silver_orders GROUP BY order_line_id "
                                      "HAVING COUNT(*) > 1 ORDER BY 1")]
    if dupes:
        return _finding(
            "Corrected rows are appended instead of merged",
            [f"{len(dupes)} order lines have two versions in silver: {', '.join(dupes)}",
             f"load_type is '{meta['load_type']}'"],
            "load_type", "merge", "Merge on order_line_id so a correction replaces the old row.")
    loaded = dict(db.execute("SELECT order_line_id, amount FROM silver_orders"))
    stale = [r["order_line_id"] for r in today if r["order_date"] <= YESTERDAY
             and loaded.get(r["order_line_id"]) != r["amount"]]
    if stale:
        return _finding(
            "The watermark skips late corrections",
            [f"{len(stale)} lines changed today but kept an older order date: {', '.join(stale)}",
             f"the watermark is on '{meta['watermark_column']}', so they were never copied"],
            "watermark_column", "modified_at", "Pick up rows by when they changed, not when they were ordered.")
    in_report = {r[0] for r in db.execute("SELECT order_line_id FROM fact_sales")}
    dropped = sorted(k for k in source_truth(client) if k not in in_report and k in loaded)
    if dropped and meta["steps"].index("fact_sales") < meta["steps"].index("dim_store"):
        return _finding(
            "The fact table loads before the store dimension",
            [f"{len(dropped)} lines are in silver but not in the report: {', '.join(dropped)}",
             "their store had no dimension row yet when the fact table joined to it"],
            "steps", ["dim_store", "fact_sales"], "Load dimensions first, then facts.")
    return None


def _finding(cause: str, evidence: list[str], field: str, value, why: str) -> dict:
    return {"cause": cause, "evidence": evidence, "field": field, "value": value, "why": why}
