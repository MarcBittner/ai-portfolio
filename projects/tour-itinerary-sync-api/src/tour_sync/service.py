import sqlite3

from .db import LOCK, log_change
from .provider import EVENTS, MANIFEST

TABLE = {"tour": "tours", "show": "shows", "person": "personnel", "leg": "legs"}
EDITABLE = {"person": {"name", "role"}, "leg": {"flight", "depart", "arrive", "status"},
            "show": {"city", "airport", "show_date", "venue"}}


class Conflict(Exception):
    def __init__(self, current):
        self.current = current


class NotFound(Exception):
    pass


def row(con, entity, entity_id):
    r = con.execute(f"SELECT * FROM {TABLE[entity]} WHERE id=?", (entity_id,)).fetchone()
    return dict(r) if r else None


def snapshot(con, tour_id):
    out = {"tour": row(con, "tour", tour_id)}
    if not out["tour"]:
        raise NotFound
    for ent, tbl in (("shows", "shows"), ("personnel", "personnel"), ("legs", "legs")):
        out[ent] = [dict(r) for r in con.execute(
            f"SELECT * FROM {tbl} WHERE tour_id=? ORDER BY id", (tour_id,))]
    out["cursor"] = cursor(con)
    return out


def cursor(con):
    return con.execute("SELECT COALESCE(MAX(seq),0) FROM changes").fetchone()[0]


def update(con, entity, entity_id, if_rev, fields):
    bad = set(fields) - EDITABLE[entity]
    if bad:
        raise ValueError(f"not editable: {sorted(bad)}")
    with LOCK:
        cur = row(con, entity, entity_id)
        if not cur:
            raise NotFound
        if cur["rev"] != if_rev:
            raise Conflict(cur)
        if fields:
            sets = ", ".join(f"{k}=?" for k in fields)
            con.execute(
                f"UPDATE {TABLE[entity]} SET {sets}, rev=rev+1 WHERE id=?",
                (*fields.values(), entity_id),
            )
        new = row(con, entity, entity_id)
        log_change(con, entity, entity_id, new["rev"], "update", new.get("tour_id", entity_id))
        return new


def add_person(con, tour_id, name, role):
    with LOCK:
        if not row(con, "tour", tour_id):
            raise NotFound
        pid = con.execute(
            "INSERT INTO personnel(tour_id, name, role) VALUES (?,?,?)", (tour_id, name, role)
        ).lastrowid
        log_change(con, "person", pid, 1, "create", tour_id)
        return row(con, "person", pid)


def changes_since(con, since, limit=200):
    rows = con.execute(
        "SELECT seq, entity, entity_id, op, rev, tour_id FROM changes WHERE seq>? ORDER BY seq LIMIT ?",
        (since, limit),
    ).fetchall()
    items = []
    for r in rows:
        d = dict(r)
        d["data"] = row(con, d["entity"], d["entity_id"])
        items.append(d)
    return {"changes": items, "cursor": items[-1]["seq"] if items else since,
            "more": len(items) == limit}


def apply_client(replica, page):
    for c in page["changes"]:
        replica.setdefault(c["entity"], {})[c["entity_id"]] = c["data"]
    return replica


def poll_provider(con):
    results = []
    with LOCK:
        for ev in EVENTS:
            seen = con.execute("SELECT 1 FROM provider_events WHERE event_id=?", (ev["event_id"],)).fetchone()
            if seen:
                results.append({"event_id": ev["event_id"], "result": "duplicate-ignored"})
                continue
            legs = con.execute("SELECT id, rev FROM legs WHERE flight=?", (ev["flight"],)).fetchall()
            for lg in legs:
                if ev["kind"] == "delay":
                    con.execute("UPDATE legs SET depart=?, arrive=?, status='delayed', rev=rev+1 WHERE id=?",
                                (ev["new_depart"], ev["new_arrive"], lg["id"]))
                elif ev["kind"] == "cancel":
                    con.execute("UPDATE legs SET status='cancelled', rev=rev+1 WHERE id=?", (lg["id"],))
                else:
                    continue
                new = row(con, "leg", lg["id"])
                log_change(con, "leg", lg["id"], new["rev"], "update", new["tour_id"])
            applied = 1 if legs and ev["kind"] in ("delay", "cancel") else 0
            try:
                con.execute("INSERT INTO provider_events VALUES (?,?,?)", (ev["event_id"], ev["flight"], applied))
            except sqlite3.IntegrityError:
                pass
            result = "applied" if applied else ("no-booking-for-flight" if not legs else "informational")
            results.append({"event_id": ev["event_id"], "flight": ev["flight"], "result": result,
                            "legs_changed": len(legs) if applied else 0})
    return results


def reconcile(con, tour_id):
    findings = []
    seen = {}
    for lg in con.execute("SELECT * FROM legs WHERE tour_id=?", (tour_id,)):
        s = seen.setdefault(lg["flight"], {"n": 0, "depart": set(), "status": set()})
        s["n"] += 1
        s["depart"].add(lg["depart"])
        s["status"].add(lg["status"])
    for flight, s in seen.items():
        m = MANIFEST.get(flight)
        if not m:
            findings.append({"flight": flight, "issue": "booked-but-unknown-to-provider"})
            continue
        if "cancelled" in s["status"]:
            findings.append({"flight": flight, "issue": "cancelled-needs-rebooking", "travellers": s["n"]})
        if m["passengers"] != s["n"]:
            findings.append({"flight": flight, "issue": "passenger-count-mismatch",
                             "ours": s["n"], "provider": m["passengers"]})
        if m["depart"] not in s["depart"]:
            findings.append({"flight": flight, "issue": "departure-time-mismatch",
                             "ours": sorted(s["depart"]), "provider": m["depart"]})
    for flight in MANIFEST:
        if flight not in seen:
            findings.append({"flight": flight, "issue": "provider-has-booking-we-lack"})
    arrivals = {}
    for sh in con.execute("SELECT * FROM shows WHERE tour_id=?", (tour_id,)):
        arrivals[sh["airport"]] = sh["show_date"]
    for p in con.execute("SELECT id, name FROM personnel WHERE tour_id=?", (tour_id,)):
        dests = {r["dest"] for r in con.execute(
            "SELECT dest FROM legs WHERE person_id=? AND status!='cancelled'", (p["id"],))}
        for ap in arrivals:
            if ap not in dests and ap != "ORD":
                findings.append({"person": p["name"], "issue": f"no-live-leg-into-{ap}"})
    return {"tour_id": tour_id, "findings": findings, "clean": not findings}
