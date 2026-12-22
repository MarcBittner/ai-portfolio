"""Managed connector or custom connector, per table. Every price is the reader's own input, not a vendor quote."""

from pydantic import BaseModel, Field


class Assumptions(BaseModel):
    managed_usd_per_million_rows: float = Field(500, ge=0, le=100000)
    engineer_usd_per_hour: float = Field(100, ge=0, le=1000)
    custom_hours_per_table_month: float = Field(4, ge=0, le=500)
    egress_usd_per_gb: float = Field(0.09, ge=0, le=10)
    bytes_per_row: float = Field(600, ge=1, le=1_000_000)
    creators_million_rows: float = Field(0.2, ge=0, le=100000)
    campaigns_million_rows: float = Field(0.01, ge=0, le=100000)
    posts_million_rows: float = Field(40, ge=0, le=100000)
    orders_million_rows: float = Field(3, ge=0, le=100000)


def compare(a: Assumptions) -> dict:
    tables = []
    for table in ("creators", "campaigns", "posts", "orders"):
        millions = getattr(a, f"{table}_million_rows")
        egress = millions * 1_000_000 * a.bytes_per_row / 1e9 * a.egress_usd_per_gb
        managed = millions * a.managed_usd_per_million_rows + egress
        custom = a.custom_hours_per_table_month * a.engineer_usd_per_hour + egress
        tables.append({"table": table, "managed_usd": round(managed, 2), "custom_usd": round(custom, 2),
                       "egress_usd": round(egress, 2), "choice": "managed" if managed <= custom else "custom"})
    return {"tables": tables, "best_mix_usd": round(sum(min(t["managed_usd"], t["custom_usd"]) for t in tables), 2),
            "all_managed_usd": round(sum(t["managed_usd"] for t in tables), 2),
            "all_custom_usd": round(sum(t["custom_usd"] for t in tables), 2)}
