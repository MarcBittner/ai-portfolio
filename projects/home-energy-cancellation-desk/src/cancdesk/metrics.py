from __future__ import annotations

import sqlite3
from pathlib import Path
from statistics import median

from .data import FIELDS

TEAMS = ["finance", "consumer", "operations", "agreed"]


def definitions() -> dict[str, str]:
    blocks = (Path(__file__).with_name("metrics.sql").read_text()).split("-- name: ")[1:]
    return {b.split("\n", 1)[0].strip(): b.split("\n", 1)[1].strip() for b in blocks}


def report(rows: list[dict]) -> dict:
    db = sqlite3.connect(":memory:")
    db.execute(f"CREATE TABLE projects ({', '.join(FIELDS)})")
    db.executemany(f"INSERT INTO projects VALUES ({', '.join('?' * len(FIELDS))})", [[r[f] for f in FIELDS] for r in rows])
    sql = definitions()
    sets = {team: dict(db.execute(sql[team]).fetchall()) for team in TEAMS}
    db.close()
    agreed = sets["agreed"]
    cards = []
    for team in TEAMS:
        counted = sets[team]
        hits = sum(counted.values())
        cards.append({
            "team": team,
            "rate": round(100 * hits / len(counted), 1),
            "cancelled": hits,
            "of": len(counted),
            "extra": len(set(counted) - set(agreed)),
            "missing": len(set(agreed) - set(counted)),
            "sql": sql[team],
        })
    days = [r["close_day"] for r in rows if r["status"] == "installed"]
    return {"cancellation": cards, "cycle_days": int(median(days)), "installed": len(days)}
