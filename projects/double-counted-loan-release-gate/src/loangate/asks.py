"""What is asked of the semantic layer, and the name each saved query is kept under."""

import hashlib
from pathlib import Path

CHANGES = ("today", "one_property", "main_property")
METRICS = {"balance": ["balance"], "late_balance": ["late_balance"],
           "late_share": ["late_balance", "balance", "late_share"]}
GROUP_BY = {"none": [], "month": ["metric_time__month"], "branch": ["loan_month__branch"],
            "county": ["loan__county"]}
ROW_METRICS = ["balance", "late_balance"]


def figure_ask(ask: dict) -> dict:
    return {"metrics": METRICS[ask["measure"]], "group_by": GROUP_BY[ask["split"]], "period": ask["period"],
            "county": ask.get("county"), "branch": ask.get("branch")}


def rows_ask(county: str | None, period: str) -> dict:
    return {"metrics": ROW_METRICS, "group_by": ["loan"], "period": period, "county": county, "branch": None}


def parts_asks(month: str) -> tuple[dict, dict]:
    """The bank's total at a month end, and the same total split by county: one has to add up to the other."""
    total = figure_ask({"measure": "balance", "split": "none", "period": month})
    return total, figure_ask({"measure": "balance", "split": "county", "period": month})


def key(ask: dict) -> str:
    return " | ".join([",".join(ask["metrics"]), ",".join(ask["group_by"]), ask["period"],
                       ask["county"] or "", ask["branch"] or ""])


def fingerprint(root: Path, change: str) -> str:
    files = [root / "semantic" / f"{change}.yml", *sorted((root / "dbt" / "models").glob("*.sql")),
             root / "dbt" / "models" / "time_spine.yml"]
    return hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest()
