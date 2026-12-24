import json
import os
import sqlite3
import subprocess

from .tickets import CLEAN, FIXES, TICKETS

CHECKS = [
    ("one_record", "One device has one record",
     ("SELECT site, mac, COUNT(*) AS records, GROUP_CONCAT(ip, ', ') AS ips\n"
     "FROM assets GROUP BY site, mac HAVING COUNT(*) > 1")),
    ("one_alert", "One event raises at most one alert",
     ("SELECT event_id, asset_mac AS mac, type, COUNT(*) AS alerts\n"
     "FROM alerts GROUP BY event_id, type HAVING COUNT(*) > 1")),
    ("newest_firmware", "Firmware matches the newest observation",
     ("SELECT a.site, a.mac, a.firmware AS shown, e.firmware AS newest\n"
     "FROM assets a JOIN events e ON e.site = a.site AND e.mac = a.mac AND e.kind = 'firmware'\n"
     "WHERE e.observed_at = (SELECT MAX(observed_at) FROM events x\n"
     "                       WHERE x.site = a.site AND x.mac = a.mac AND x.kind = 'firmware')\n"
     "  AND a.firmware <> e.firmware\n"
     "GROUP BY a.site, a.mac, a.firmware, e.firmware")),
]


def ticket(ticket_id):
    return next((t for t in [*TICKETS, CLEAN] if t["id"] == ticket_id), None)


def _consume(events, fixes):
    done = subprocess.run(
        [os.environ.get("REPLAY_BIN", "./consumer")],
        input=json.dumps({"events": events, "fixes": {name: name in fixes for name in FIXES}}),
        capture_output=True, text=True, timeout=10, check=True,
    )
    return json.loads(done.stdout)


def _violations(delivered, step):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(
        "CREATE TABLE events(kind, site, mac, firmware, observed_at);"
        "CREATE TABLE assets(key, site, mac, ip, firmware);"
        "CREATE TABLE alerts(event_id, asset_mac, type);"
    )
    db.executemany("INSERT INTO events VALUES(?,?,?,?,?)",
                   [(e["kind"], e.get("site"), e.get("mac"), e.get("firmware"), e["observed_at"]) for e in delivered])
    db.executemany("INSERT INTO assets VALUES(?,?,?,?,?)",
                   [(a["key"], a["site"], a["mac"], a["ip"], a["firmware"]) for a in step["assets"]])
    macs = {a["key"]: a["mac"] for a in step["assets"]}
    db.executemany("INSERT INTO alerts VALUES(?,?,?)",
                   [(a["event_id"], macs[a["asset"]], a["type"]) for a in step["alerts"]])
    found = {}
    for check_id, _, sql in CHECKS:
        rows = [dict(r) for r in db.execute(sql)]
        if rows:
            found[check_id] = rows
    db.close()
    return found


def replay(ticket_id, fixes):
    events = ticket(ticket_id)["events"]
    steps, first = [], {}
    for i, step in enumerate(_consume(events, fixes)):
        found = _violations(events[: i + 1], step)
        for check_id in found:
            first.setdefault(check_id, step["seq"])
        steps.append({"seq": step["seq"], "log": step["log"], "event": events[i], "broken": sorted(found)})
    final_rows = found
    checks = [{"id": c, "name": n, "sql": s, "rows": final_rows.get(c, []), "passed": c not in final_rows,
               "first_bad_step": first.get(c) if c in final_rows else None} for c, n, s in CHECKS]
    bad = [c["first_bad_step"] for c in checks if not c["passed"]]
    return {"ticket": ticket_id, "fixes": sorted(fixes), "steps": steps, "checks": checks,
            "first_divergence": min(bad) if bad else None, "assets": step["assets"], "alerts": step["alerts"]}


def validate(fixes):
    """Run one candidate build against every capture, not only the ticket being worked."""
    rows = []
    for t in [*TICKETS, CLEAN]:
        result = replay(t["id"], fixes)
        rows.append({"ticket": t["id"], "title": t["title"], "passed": all(c["passed"] for c in result["checks"]),
                     "failed": [c["name"] for c in result["checks"] if not c["passed"]]})
    return {"fixes": sorted(fixes), "rows": rows, "passed": all(r["passed"] for r in rows)}
