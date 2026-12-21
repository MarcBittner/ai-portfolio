"""Deterministic synthetic custodian feeds: three daily batches of position rows."""
from __future__ import annotations

SECURITIES = {
    "US912828ZT": ("UST 2.5% 2030", "GOVT", 98.4),
    "US037833100": ("Apple common", "EQTY", 189.2),
    "XS2345678": ("Utility 4.1% 2034", "CORP", 101.7),
    "US46625H100": ("Bank common", "EQTY", 152.3),
    "US31846V": ("Agency MBS pool", "MBS", 96.2),
    "XS9988776": ("Infra loan note", "PRIV", 100.0),
}
PORTFOLIOS = ["LTC-A", "LTC-B", "ANN-C"]


def _row(day, pf, sec, qty, px, src="custodian-1"):
    return {"as_of": day, "portfolio": pf, "security_id": sec, "quantity": qty, "price": px, "source": src}


def _base(day, drift):
    rows = []
    for i, pf in enumerate(PORTFOLIOS):
        for j, (sec, (_, _, px)) in enumerate(SECURITIES.items()):
            qty = 1000 * (i + 1) * (j + 1)
            rows.append(_row(day, pf, sec, qty, round(px + drift * (j + 1) * 0.1, 2) if j < 2 else px))
    return rows


def batch(n: int) -> list[dict]:
    """Batch 1 is clean-ish; 2 changes a few rows, repeats rows and carries bad data; 3 corrects them."""
    if n == 1:
        rows = _base("2026-12-01", 0)
        rows[3]["price"] = None
        return rows
    if n == 2:
        rows = _base("2026-12-02", 1)
        rows[0]["quantity"] = 2500
        rows[7]["quantity"] = -40
        rows[9]["price"] = 9999.0
        rows.append(_row("2026-12-02", "LTC-A", "ZZ0000000", 100, 10.0))
        rows.append(dict(rows[1]))
        return rows
    if n == 3:
        rows = _base("2026-12-03", 2)
        rows[0]["quantity"] = 2500
        return rows
    raise ValueError("batch must be 1, 2 or 3")
