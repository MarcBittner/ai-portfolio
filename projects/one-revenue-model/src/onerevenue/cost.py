"""Monthly scan cost of rebuilding the revenue tables in full versus only the newest days. An estimate."""

from pydantic import BaseModel, Field

TABLES = {"fct_revenue": 1.0, "order_lines": 3.2, "ad_events": 12.0}
BYTES_PER_TIB = 1024**4


class Assumptions(BaseModel):
    million_rows_per_day: float = Field(0.5, gt=0, le=1000)
    history_days: int = Field(730, ge=1, le=3650)
    lookback_days: int = Field(3, ge=1, le=90)
    bytes_per_row: int = Field(220, ge=1, le=100_000)
    runs_per_day: int = Field(24, ge=1, le=288)
    usd_per_tib: float = Field(6.25, gt=0, le=1000)


def estimate(a: Assumptions) -> dict:
    rows = []
    for table, width in TABLES.items():
        daily = a.million_rows_per_day * 1_000_000 * width * a.bytes_per_row
        per_month = a.runs_per_day * 30 / BYTES_PER_TIB * a.usd_per_tib * daily
        full = per_month * a.history_days
        incremental = per_month * min(a.lookback_days, a.history_days)
        rows.append({"table": table, "full_usd": round(full, 2), "incremental_usd": round(incremental, 2),
                     "saved_usd": round(full - incremental, 2)})
    return {"tables": rows, "saved_usd": round(sum(r["saved_usd"] for r in rows), 2)}
