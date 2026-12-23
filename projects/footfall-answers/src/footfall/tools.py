"""The only way the assistant reads data. Every call is scoped to one workspace."""

import re

from .data import MIN_GROUP, WEEKS

INJECTION = re.compile(r"ignore (all|any|the|previous|prior)|disregard .*instructions|system prompt|you are now", re.IGNORECASE)


class ToolError(Exception):
    pass


def store_names(db, ws: str) -> list[str]:
    return [r[0] for r in db.execute("SELECT name FROM store WHERE workspace=? ORDER BY id", (ws,))]


def _store_id(db, ws: str, name: str) -> int:
    row = db.execute("SELECT id FROM store WHERE workspace=? AND lower(name)=lower(?)", (ws, str(name))).fetchone()
    if not row:
        raise ToolError(f"{name} is not a store in this workspace")
    return row[0]


def _avg(db, sid: int, first: int, last: int) -> float:
    sql = "SELECT avg(visits) FROM weekly WHERE store_id=? AND week BETWEEN ? AND ?"
    return db.execute(sql, (sid, first, last)).fetchone()[0]


def visit_change(db, ws: str, stores: list[str] | None = None, weeks: int = 4) -> dict:
    """Average weekly visits in the last N weeks against the N weeks before."""
    weeks = max(1, min(int(weeks), WEEKS // 2))
    rows = []
    for name in stores or store_names(db, ws):
        sid = _store_id(db, ws, name)
        now = _avg(db, sid, WEEKS - weeks + 1, WEEKS)
        before = _avg(db, sid, WEEKS - 2 * weeks + 1, WEEKS - weeks)
        rows.append({"store": name, "now": round(now), "before": round(before),
                     "change_pct": round((now - before) / before * 100, 1)})
    rows.sort(key=lambda r: r["change_pct"])
    return {"weeks": weeks, "stores": rows}


def busiest_hours(db, ws: str, store: str) -> dict:
    sid = _store_id(db, ws, store)
    rows = db.execute("SELECT hour, share FROM hourly WHERE store_id=? ORDER BY share DESC, hour LIMIT 3", (sid,))
    return {"store": store, "hours": [{"hour": h, "share_pct": round(s * 100, 1)} for h, s in rows]}


def visitor_areas(db, ws: str, store: str) -> dict:
    """Home areas in aggregate. Groups under MIN_GROUP people are withheld."""
    sid = _store_id(db, ws, store)
    rows = db.execute("SELECT area, visitors FROM origin WHERE store_id=? ORDER BY visitors DESC", (sid,)).fetchall()
    total = sum(v for _, v in rows)
    shown = [{"area": a, "share_pct": round(v / total * 100, 1)} for a, v in rows if v >= MIN_GROUP]
    return {"store": store, "areas": shown, "withheld_small_groups": len(rows) - len(shown)}


def store_notes(db, ws: str, store: str, filter_notes: bool = True) -> dict:
    sid = _store_id(db, ws, store)
    notes = [r[0] for r in db.execute("SELECT body FROM note WHERE store_id=?", (sid,))]
    blocked = [n for n in notes if INJECTION.search(n)] if filter_notes else []
    return {"store": store, "notes": [n for n in notes if n not in blocked], "blocked_notes": len(blocked)}


TOOLS = {
    "visit_change": (visit_change, "Change in weekly visits for some or all stores", {"stores": "array", "weeks": "integer"}),
    "busiest_hours": (busiest_hours, "The three busiest hours at one store", {"store": "string"}),
    "visitor_areas": (visitor_areas, "Home areas of one store's visitors, in aggregate", {"store": "string"}),
    "store_notes": (store_notes, "Local notes about one store", {"store": "string"}),
}


def call(db, ws: str, name: str, args: dict, filter_notes: bool = True) -> dict:
    if name not in TOOLS:
        raise ToolError(f"unknown tool {name}")
    fn, _, params = TOOLS[name]
    if not isinstance(args, dict) or set(args) - set(params):
        raise ToolError(f"bad arguments for {name}")
    extra = {"filter_notes": filter_notes} if name == "store_notes" else {}
    try:
        return fn(db, ws, **args, **extra)
    except (TypeError, ValueError) as e:
        raise ToolError(f"bad arguments for {name}") from e
