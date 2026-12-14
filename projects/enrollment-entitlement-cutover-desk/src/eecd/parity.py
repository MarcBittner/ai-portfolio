"""Replay the legacy and the new service against the order record and say which side is wrong, and why."""
from datetime import date

from eecd import estate

CAUSES = {
    "C1": ("Extension order not carried into the new service", "course"),
    "C2": ("Certification attempt not created in the new service", "attempt"),
    "C3": ("Entitlement record missing in the new service", "course"),
    "C4": ("Entitlement has no sign-in link to the identity provider", "ident"),
    "C5": ("Legacy still grants access after a refund", "retire"),
    "C6": ("Legacy did not apply a transfer", "retire"),
    "C7": ("Same expiry, written in a different time zone", None),
    "C8": ("Both systems disagree with the order record", "course"),
    "C9": ("Expiry differs from the order record", "course"),
}


def _d(rec: dict | None) -> date | None:
    return date.fromisoformat(rec["expires"][:10]) if rec else None


def _same(a: dict | None, b: dict | None) -> bool:
    if a is None or b is None:
        return a is b
    return abs((_d(a) - _d(b)).days) <= 1 and a.get("attempts", 0) == b.get("attempts", 0)


def classify(item: str, legacy: dict | None, new: dict | None, exp: dict | None, orders: list[dict]) -> tuple[str, str | None]:
    if new is not None and exp is not None and new.get("subject", "x") is None and _same(new, exp):
        return "migration", "C4"
    if _same(legacy, new):
        if not _same(new, exp):
            return "both", "C8"
        lt = (legacy or {}).get("expires", "")
        raw = len(lt) > 10 and (lt[:10] != new["expires"][:10] or lt[10:19] != "T00:00:00")
        return ("benign", "C7") if raw else ("match", None)
    new_ok, legacy_ok = _same(new, exp), _same(legacy, exp)
    kinds = {o["status"] for o in orders}
    if new_ok and not legacy_ok:
        if "transferred" in kinds:
            return "legacy", "C6"
        if "refunded" in kinds or "cancelled" in kinds:
            return "legacy", "C5"
        return "legacy", "C9"
    if legacy_ok and not new_ok:
        if new is None:
            return "migration", "C3"
        if new.get("attempts", 0) != (exp or {}).get("attempts", 0):
            return "migration", "C2"
        if any(o["sku"].startswith("ext") for o in orders):
            return "migration", "C1"
        return "migration", "C9"
    return "both", "C8"


def compare(data: dict | None = None, orders: list[dict] | None = None) -> dict:
    data = data or estate.build()
    orders = estate.ORDERS if orders is None else orders
    by_student: dict[str, list[dict]] = {}
    for o in orders:
        by_student.setdefault(o["student"], []).append(o)
        if o.get("to"):
            by_student.setdefault(o["to"], []).append(o)
    keys = sorted(set(data["legacy"]) | set(data["new"]) | set(data["expected"]))
    rows = []
    for stu, item in keys:
        L, N, E = data["legacy"].get((stu, item)), data["new"].get((stu, item)), data["expected"].get((stu, item))
        status, cause = classify(item, L, N, E, by_student.get(stu, []))
        rows.append({"student": stu, "name": estate.NAMES.get(stu, stu), "item": item, "status": status, "cause": cause,
                     "cause_title": CAUSES[cause][0] if cause else "", "legacy": L, "new": N, "expected": E})
    total = len(rows)
    count = {s: sum(r["status"] == s for r in rows) for s in ("match", "benign", "migration", "legacy", "both")}
    causes: dict[str, int] = {}
    for r in rows:
        if r["cause"] and r["status"] in ("migration", "legacy", "both"):
            causes[r["cause"]] = causes.get(r["cause"], 0) + 1
    return {"as_of": estate.AS_OF, "total": total, "counts": count, "open_causes": causes,
            "parity": round((count["match"] + count["benign"]) / total, 4), "rows": rows,
            "causes": {k: v[0] for k, v in CAUSES.items()}}


def explain(student: str, orders: list[dict] | None = None) -> dict:
    orders = estate.ORDERS if orders is None else orders
    rep = compare(orders=orders)
    mine = [o for o in orders if o["student"] == student or o.get("to") == student]
    return {"student": student, "name": estate.NAMES.get(student, student),
            "orders": [{**o, "title": estate.CATALOG[o["sku"]]["title"]} for o in mine],
            "records": [r for r in rep["rows"] if r["student"] == student],
            "rule": "Refunded and cancelled orders grant nothing; a transferred order grants to the new holder; an extension adds days to the course it names; a bundle grants each part."}

