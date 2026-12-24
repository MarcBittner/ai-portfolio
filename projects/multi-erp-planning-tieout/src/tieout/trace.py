"""From one number in the planning table back to the file lines it is made of."""

from .models import TraceRequest
from .pipeline import Result, rows

SHOWN = 60


def trace(r: Result, req: TraceRequest) -> dict:
    con = r.con
    assert con is not None
    where, params = "g.sku = ? AND g.period = ?", [req.sku, req.period]
    if req.source:
        where, params = where + " AND g.source = ?", [*params, req.source]
    if req.customer:
        where, params = where + " AND g.customer = ?", [*params, req.customer]
    total = rows(
        con,
        f"""
        SELECT count(*) AS lines, CAST(coalesce(sum(units), 0) AS BIGINT) AS units,
               CAST(coalesce(sum(usd_cents), 0) AS BIGINT) AS usd_cents FROM gold_line g WHERE {where}""",
        params,
    )[0]
    recorded = rows(
        con,
        f"""
        SELECT g.source, c.file, b.line_no, b.raw, g.customer, s.eaches, b.unit, b.currency, fx.rate_e4,
               g.src_qty, g.src_amount, g.units, g.usd_cents
        FROM gold_line g
        JOIN bronze_line b ON b.source = g.source AND b.line_no = g.line_no
        JOIN bronze_control c ON c.source = g.source
        JOIN silver_recorded s ON s.source = g.source AND s.line_no = g.line_no
        JOIN fx ON fx.currency = b.currency
        WHERE NOT g.is_split AND {where} ORDER BY abs(g.units) DESC, g.source, b.line_no LIMIT {SHOWN}""",
        params,
    )
    split_lines = rows(
        con,
        f"""
        SELECT g.line_no, b.raw, c.file, any_value(s.customer) AS customer, any_value(s.basis) AS basis,
               any_value(s.src_qty) AS line_units, any_value(s.line_cents) AS line_cents
        FROM gold_line g
        JOIN gold_split s ON s.line_no = g.line_no AND s.sku = g.sku AND s.period = g.period
        JOIN bronze_line b ON b.source = 'jde' AND b.line_no = g.line_no
        JOIN bronze_control c ON c.source = 'jde'
        WHERE g.is_split AND {where} GROUP BY g.line_no, b.raw, c.file ORDER BY g.line_no""",
        params,
    )
    for s in split_lines:
        s["shares"] = rows(
            con,
            """
            SELECT sku, period, workdays, mix_units, mix_cents, share_units, share_cents,
                   extra_unit, extra_cent, units, usd_cents
            FROM gold_split WHERE line_no = ? ORDER BY period, sku""",
            [s["line_no"]],
        )
    return {
        "run_id": r.run_id,
        "sku": req.sku,
        "period": req.period,
        "source": req.source,
        "customer": req.customer,
        **total,
        "recorded": recorded,
        "split": split_lines,
    }
