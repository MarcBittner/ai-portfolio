"""All arithmetic. The model never produces a number that is shown as a result."""
from __future__ import annotations

from .factors import BY_ID


def line_kg(qty: float, mass_g: float, factor_id: str) -> float:
    return round(qty * mass_g / 1000.0 * BY_ID[factor_id].kg_co2e_per_kg, 4)


def totals(rows: list[dict]) -> dict:
    by_cat: dict[str, float] = {}
    total = 0.0
    for r in rows:
        v = r.get("kg_co2e")
        if v is None:
            continue
        total += v
        cat = BY_ID[r["factor_id"]].category
        by_cat[cat] = round(by_cat.get(cat, 0.0) + v, 4)
    return {"total_kg": round(total, 4), "by_category": by_cat}
