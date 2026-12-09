"""What the estimating grid shows. Built from the rows as rendered, not from the registry's formulas."""

from . import data


def grid(eid: str, v: int | None = None) -> dict:
    est = data.latest(eid) if v is None else data.version(eid, v)
    rows = []
    for ln in est.lines:
        rows.append({"id": ln.id, "trade": ln.trade, "csi": ln.csi, "desc": ln.desc, "qty": ln.qty, "unit": ln.unit,
                     "unit_cents": ln.unit_cents, "extended_cents": ln.qty * ln.unit_cents, "priced": ln.priced})
    direct = sum(r["extended_cents"] for r in rows)
    markup = direct * data.MARKUP_BP // 10000
    cont = direct * data.CONTINGENCY_BP // 10000
    return {"id": est.id, "name": est.name, "kind": est.kind, "version": est.version, "rows": rows,
            "direct_cents": direct, "markup_cents": markup, "contingency_cents": cont,
            "total_cents": direct + markup + cont}


def value_of(ref: tuple) -> int:
    what, eid, v, *rest = ref
    g = grid(eid, v)
    if what == "total":
        return g["total_cents"]
    if what == "rate":
        trade = rest[0]
        rows = [r for r in g["rows"] if r["trade"] == trade and r["unit"] == data.PRIMARY_UNIT[trade]]
        qty = sum(r["qty"] for r in rows)
        return round(sum(r["extended_cents"] for r in rows) / qty) if qty else 0
    if what == "line":
        return next(r["extended_cents"] for r in g["rows"] if r["id"] == rest[0])
    raise KeyError(what)
