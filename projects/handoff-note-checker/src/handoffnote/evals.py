"""Regression suite over the labelled calls, with a ship or hold gate.  python -m handoffnote.evals"""

import sqlite3

from . import data, loop, reader
from .tools import FIELDS, show


def score(read) -> dict:
    """read(transcript) -> {field: value}. A wrong or unstated figure and a missed one both count against it."""
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE results(call TEXT, field TEXT, want TEXT, got TEXT, ok INTEGER)")
    for call in data.CALLS:
        got = read(call["text"])
        for field in FIELDS:
            want, have = call["truth"].get(field), got.get(field)
            if want is not None or have is not None:
                db.execute("INSERT INTO results VALUES (?,?,?,?,?)", (call["id"], field, None if want is None else show(field, want), None if have is None else show(field, have), want == have))
    right, total = db.execute("SELECT SUM(ok), COUNT(*) FROM results").fetchone()
    fields = {FIELDS[f]: [r, t] for f, r, t in db.execute("SELECT field, SUM(ok), COUNT(*) FROM results GROUP BY field")}
    misses = [{"call": c, "field": FIELDS[f], "want": w, "got": g} for c, f, w, g in db.execute("SELECT call, field, want, got FROM results WHERE ok = 0 ORDER BY call, field")]
    return {"right": right, "total": total, "fields": fields, "misses": misses}


def compare() -> dict:
    old, new = (score(lambda t, v=v: loop.run(t, reader.stand_in(v))["facts"]) for v in ("v1", "v2"))
    worse = [f for f, (r, _) in new["fields"].items() if r < old["fields"].get(f, [0])[0]]
    ship = new["right"] > old["right"] and not worse
    return {"v1": old, "v2": new, "worse": worse, "verdict": "SHIP version 2" if ship else "HOLD version 2", "calls": len(data.CALLS)}


if __name__ == "__main__":
    report = compare()
    print(f"v1 {report['v1']['right']}/{report['v1']['total']}  v2 {report['v2']['right']}/{report['v2']['total']}  {report['verdict']}")
    raise SystemExit(0 if report["verdict"].startswith("SHIP") else 1)
