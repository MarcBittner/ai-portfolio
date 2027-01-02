"""The plan as a CSV file: sentence, price and assumptions on top, then the month table."""

import csv
import io

from buyercash import engine, page, words


def safe_cell(value):
    """A spreadsheet runs text that begins like a formula; numbers, negative ones too, stay numbers."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def plan_csv(data: engine.Data, price: int) -> str:
    plan = engine.plan(data, price)
    kind = words.lead_kind(plan)
    usual, late = (engine.run(data, kind, price, case) for case in (engine.USUAL, engine.LATE))
    rows = [
        ["Plan", words.headline(data, plan)],
        ["Price of a trial, dollars", price],
        ["Month table for", words.kind_name(data, kind)],
        *(["Assumption", line] for line in page.assumption_lines(data)),
        [],
        ["Month", "Usual: in", "Usual: out", "Usual: cash", "Late: in", "Late: out", "Late: cash"],
        *(
            [words.month_name(data, u.month), u.money_in, u.money_out, u.cash, x.money_in, x.money_out, x.cash]
            for u, x in zip(usual.months, late.months, strict=True)
        ),
    ]
    out = io.StringIO()
    csv.writer(out).writerows([safe_cell(c) for c in row] for row in rows)
    return out.getvalue()
