"""A small GraphQL subset for the storefront connector: { orders(status: "x") { field ... } }."""

import re

from igld import sim

FIELDS = ("id", "sku", "qty", "total", "currency", "customer")
_Q = re.compile(r'^\s*\{\s*orders\s*(?:\(\s*first\s*:\s*(\d+)\s*\))?\s*\{([^{}]*)\}\s*\}\s*$')


def execute(query: str) -> dict:
    m = _Q.match(query)
    if not m:
        return {"errors": [{"message": 'Only { orders(first: N) { fields } } is supported'}]}
    first = int(m.group(1) or 10)
    wanted = m.group(2).replace(",", " ").split()
    bad = [f for f in wanted if f not in FIELDS]
    if bad or not wanted:
        return {"errors": [{"message": f"Cannot query field {bad[0] if bad else '(none)'} on Order; available: {', '.join(FIELDS)}"}]}
    rows = [e["payload"] for e in sim.events("clean") if e["type"] == "order.created"][:first]
    return {"data": {"orders": [{f: r[f] for f in wanted} for r in rows]}}
