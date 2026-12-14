"""The entitlement rules, written once: what each order grants, for how long, and to whom."""
from datetime import date, timedelta

from eecd.estate import CATALOG


def _end(start: str, days: int) -> str:
    return (date.fromisoformat(start) + timedelta(days=days)).isoformat()


def expected(orders: list[dict]) -> dict:
    out: dict[tuple[str, str], dict] = {}
    exts = []
    for o in orders:
        if o["status"] in ("refunded", "cancelled"):
            continue
        holder = o.get("to", o["student"]) if o["status"] == "transferred" else o["student"]
        sku = CATALOG[o["sku"]]
        parts = sku["parts"] if sku["kind"] == "bundle" else [o["sku"]]
        for p in parts:
            c = CATALOG[p]
            if c["kind"] == "course":
                start = o.get("start", o["date"])
                out[(holder, "course:" + c["course"])] = {"expires": _end(start, c["days"]), "attempts": 0}
            elif c["kind"] == "attempt":
                out[(holder, "attempt:cert")] = {"expires": _end(o["date"], c["days"]), "attempts": 1}
            elif c["kind"] == "extension":
                exts.append((holder, "course:" + o["course"], c["days"]))
    for holder, item, days in exts:
        if (holder, item) in out:
            out[(holder, item)]["expires"] = _end(out[(holder, item)]["expires"], days)
    return out
