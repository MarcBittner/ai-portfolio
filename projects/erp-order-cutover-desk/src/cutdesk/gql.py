import re

FIELDS = {"order_id": "id", "customer": "customer", "sku": "sku", "qty": "qty", "total": "total", "status": "status", "erpRef": "erpRef", "attempts": "attempts", "source": "source"}


def _selection(q, start):
    depth, i = 0, start
    while i < len(q):
        if q[i] == "{":
            depth += 1
        elif q[i] == "}":
            depth -= 1
            if depth == 0:
                return q[start + 1:i]
        i += 1
    raise ValueError("unbalanced braces")


def _project(order, sel):
    names = sel.split()
    out = {}
    for n in names:
        if n == "id":
            out["id"] = order["order_id"]
        elif n in order:
            out[n] = order[n]
        else:
            raise ValueError(f"unknown field {n}")
    return out


def run(query: str, orders: dict):
    q = query.strip()
    q = re.sub(r"^query\s*\w*\s*", "", q)
    m = re.match(r"\{\s*(orders|order)\s*(\(([^)]*)\))?\s*\{", q)
    if not m:
        raise ValueError("supported: { orders { ... } } and { order(id: \"X\") { ... } }")
    sel = _selection(q, m.end() - 1)
    if m.group(1) == "orders":
        return {"orders": [_project(o, sel) for o in orders.values()]}
    a = re.search(r'id\s*:\s*"([^"]+)"', m.group(3) or "")
    if not a:
        raise ValueError("order needs id")
    o = orders.get(a.group(1))
    return {"order": _project(o, sel) if o else None}
