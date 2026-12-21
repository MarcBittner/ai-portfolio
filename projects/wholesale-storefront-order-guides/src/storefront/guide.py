from .catalog import BY_SKU, OPERATORS


def order_guide(operator: str) -> dict | None:
    op = OPERATORS.get(operator)
    if op is None:
        return None
    rows = []
    for sku, usual in op["guide"].items():
        item = BY_SKU[sku]
        short = op["par"][sku] - op["on_hand"][sku]
        rows.append({"sku": sku, "name": item.name, "pack": item.pack, "category": item.category,
                     "case_cents": item.case_cents, "usual_qty": usual,
                     "par": op["par"][sku], "on_hand": op["on_hand"][sku],
                     "suggested_qty": max(short, 0)})
    return {"operator": operator, "name": op["name"], "rows": rows}
