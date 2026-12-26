"""Proves a reading against the client's payout advice in SQL, and posts it once. The ledger is replayed for each request."""
import sqlite3
from pathlib import Path

from . import parse, reading

SCHEMA = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")
SHOWN = 12


class Refused(ValueError):
    """The file may not be loaded."""


def _stage(db: sqlite3.Connection, rows: list[dict], advice: dict) -> None:
    db.execute("DELETE FROM staging")
    db.execute("DELETE FROM advice")
    db.executemany("INSERT INTO staging VALUES (:line, :id, :reference, :day, :currency, :net, :merchant, :left_out)", rows)
    db.executemany("INSERT INTO advice VALUES (?, ?, ?)", [(*k, v) for k, v in advice.items()])


def _post(db: sqlite3.Connection, source: str) -> int:
    before = db.total_changes
    db.execute("INSERT INTO ledger SELECT id, reference, day, currency, net_minor, merchant, ? FROM staging "
               "WHERE left_out = '' ON CONFLICT (id) DO NOTHING", (source,))
    return db.total_changes - before


def _conflicts(db: sqlite3.Connection) -> list[str]:
    return [f"Line {c['line']}: transaction {c['id'][:40]} is already in the ledger with {parse.show(c['loaded_minor'], c['loaded_currency'])} "
            f"{c['loaded_currency']} of {c['loaded_day']}, this reading makes it {parse.show(c['net_minor'], c['currency'])} {c['currency']}."
            for c in db.execute("SELECT * FROM conflicts ORDER BY line LIMIT ?", (SHOWN,))]


def _closes(db: sqlite3.Connection) -> bool:
    return not db.execute("SELECT 1 FROM proof WHERE total_minor IS NOT file_minor LIMIT 1").fetchone()


def replay(loads: list[dict]) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    for x in loads:
        rows, problems = reading.apply(parse.table(x["text"]), x["reading"])
        _stage(db, rows, parse.advice(x["advice"]))
        if problems or _conflicts(db) or not _closes(db):
            raise Refused(f"The earlier load of {x['name']} no longer proves itself. Reset the sample data.")
        _post(db, x["name"])
    return db


def balances(db: sqlite3.Connection) -> list[dict]:
    return [{"merchant": b["merchant"] or "No merchant", "currency": b["currency"], "rows": b["n"],
             "total": parse.show(b["total"], b["currency"])}
            for b in db.execute("SELECT merchant, currency, COUNT(*) AS n, SUM(net_minor) AS total FROM ledger "
                                "GROUP BY merchant, currency ORDER BY merchant, currency LIMIT 300")]


def _hints(rows: list[dict], day: str, currency: str, gap: int) -> list[str]:
    mine = [x for x in rows if x["day"] == day and x["currency"] == currency]
    name = lambda x: f"Line {x['line']} ({x['id'][:30]}): {parse.show(abs(x['net']), currency)}"  # noqa: E731
    out = [f"{name(x)} counted with the wrong sign gives this gap." for x in mine if not x["left_out"] and 2 * x["net"] == gap]
    out += [f"{name(x)} counted by mistake gives this gap." for x in mine if not x["left_out"] and x["net"] == gap]
    out += [f"{name(x)} left out by mistake gives this gap." for x in mine if x["left_out"] and x["net"] == -gap]
    return out[:3]


def check(loads: list[dict], file: dict, r: dict, db: sqlite3.Connection | None = None) -> dict:
    from . import search  # search uses the same pieces

    table = parse.table(file["text"])
    advice = parse.advice(file["advice"])
    db = db or replay(loads)
    lacking = [reading.FIELDS[f] for f in reading.REQUIRED if f not in r["columns"]]
    out = {"state": "unread", "problems": [], "more_problems": 0, "totals": [], "closed": 0, "left_out": [], "rows": len(table["rows"]),
           "lacking": bool(lacking), "changes": [], "balances": balances(db), "says": reading.describe(r)}
    if loads:
        last = loads[-1]
        out["changes"] = reading.changes(parse.table(last["text"]), last["reading"], table, r)
    if lacking:
        out["problems"] = [f"Choose the column for: {', '.join(lacking)}."]
        return out
    rows, problems = reading.apply(table, r)
    _stage(db, rows, advice)
    problems += _conflicts(db)
    out["problems"], out["more_problems"] = problems[:SHOWN], max(0, len(problems) - SHOWN)
    out["left_out"] = [{"line": x["line"], "id": x["id"], "amount": parse.show(x["net"], x["currency"]), "currency": x["currency"],
                        "why": x["left_out"]} for x in rows if x["left_out"]][:50]
    for p in db.execute("SELECT * FROM proof ORDER BY day, currency LIMIT 400").fetchall():
        gap = None if p["total_minor"] is None else p["file_minor"] - p["total_minor"]
        out["totals"].append({"day": p["day"], "currency": p["currency"], "file": parse.show(p["file_minor"], p["currency"]),
                              "advice": parse.show(p["total_minor"], p["currency"]), "gap": parse.show(gap, p["currency"]),
                              "hints": _hints(rows, p["day"], p["currency"], gap) if gap else []})
        out["closed"] += gap == 0
    if problems:
        return out
    if not _closes(db):
        out["state"] = "off"
    elif not r["confirmed"] and (words := reading.unexplained(r)):  # without their meaning the other readings cannot be tried
        out["problems"] = [f"Say what this means: {', '.join(w[:30] for w in words[:5])}. Until then other readings cannot be ruled out."]
    elif not r["confirmed"] and len(search.search(loads, file, r, db)["found"]) > 1:
        out["state"] = "ask"
    else:
        out["state"] = "ready"
    return out


def load(loads: list[dict], x: dict) -> dict:
    db = replay(loads)
    c = check(loads, x, x["reading"], db)
    if c["state"] != "ready":
        raise Refused({"unread": "Some rows cannot be read yet.", "off": "The totals do not match the payout advice.",
                       "ask": "Two readings fit. Ask the client which one is right."}[c["state"]] + " Nothing was loaded.")
    counted = db.execute("SELECT COUNT(*) FROM staging WHERE left_out = ''").fetchone()[0]
    posted = _post(db, x["name"])
    return {"posted": posted, "already": counted - posted, "left_out": c["rows"] - counted, "balances": balances(db)}
