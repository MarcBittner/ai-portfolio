"""Patch rings for a health system: clinical devices go last, and a ring is released only when the one before it is healthy."""

import sqlite3

from mecmdesk import sitedata as sd

RINGS = ["Pilot: IT", "Ring 1: registration", "Ring 2: nurse stations", "Ring 3: imaging and lab"]
MIN_COMPLIANCE = 95.0
MIN_HEALTH = 97.0


def rings(db: sqlite3.Connection) -> list[dict]:
    rows = db.execute(
        "SELECT s.Ring, COUNT(*) n, SUM(u.Status = 'Installed') installed, SUM(u.Status = 'Failed') failed, "
        "SUM(c.ClientActive) active FROM v_R_System s JOIN v_UpdateComplianceStatus u USING (ResourceID) "
        "JOIN v_CH_ClientSummary c USING (ResourceID) GROUP BY s.Ring ORDER BY s.Ring"
    ).fetchall()
    out, held_by = [], ""
    for r in rows:
        compliance = round(100 * r["installed"] / r["n"], 1)
        health = round(100 * r["active"] / r["n"], 1)
        passed = compliance >= MIN_COMPLIANCE and health >= MIN_HEALTH
        decision = f"held by {held_by}" if held_by else ("healthy" if passed else "halt")
        out.append({"ring": RINGS[r["Ring"]], "devices": r["n"], "installed": r["installed"], "failed": r["failed"],
                    "compliance": compliance, "health": health, "decision": decision})
        if not passed and not held_by:
            held_by = RINGS[r["Ring"]]
    return out


def sites(db: sqlite3.Connection) -> list[dict]:
    rows = db.execute(
        "SELECT s.Site, COUNT(*) n, SUM(u.Status = 'Installed') installed, SUM(u.Status = 'Failed') failed "
        "FROM v_R_System s JOIN v_UpdateComplianceStatus u USING (ResourceID) GROUP BY s.Site"
    ).fetchall()
    return [{"site": sd.SITES[r["Site"]][0], "devices": r["n"], "failed": r["failed"],
             "compliance": round(100 * r["installed"] / r["n"], 1)} for r in rows]
