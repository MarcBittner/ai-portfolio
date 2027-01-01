"""The usual way, built as a careful team would, as the control for the 200 records.

One pipeline reads everything. Each row says when anything about the fact last came in, and
whether some entry disagrees with the number or is newer than it, because a room under time
pressure wants to know both. At the end, every medical value and the medical source's name
are blanked for a reader who may not see them.
"""
from .sheet import FACTS, PLAYER, chosen_row, distance_row, show, status_row, when
from .store import sql


def usual_sheet(store):
    with store.reader("doctor") as con:
        rows = [chosen_row(con, f) for f in ("minutes", "threes", "pay", "height")]
        rows += [distance_row(con), status_row(con)]
        notes = con.execute(sql("medical"), {"player": PLAYER}).fetchall()
        for row in rows:
            entries = [r["entered"] for r in con.execute(
                "SELECT entered FROM claim_shared WHERE player = ? AND fact = ?", (PLAYER, row["id"]))]
            about = [n for n in notes if n["fact"] == row["id"] or (row["id"] == "status" and n["newer"])]
            entries += [n["entered"] for n in about]
            if row["id"] == "status":
                entries += [r[0] for r in con.execute("SELECT released_at FROM claim_release")]
            row["updated"] = when(max(entries)) if entries else None
            differs = any(n["fact"] and show(n["fact"], n["value"]) != row["value"] for n in about)
            newer = row["id"] == "status" and any(n["newer"] for n in about)
            row["check"] = "to be confirmed" if differs or newer else ""
    # Blanked at the end: note texts, medical values and the name of the medical source were never copied
    # into a row, so what is left is the number, its shared source, the time and the flag.
    return {"reader": "scout", "rows": rows}
