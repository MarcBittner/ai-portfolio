"""Which starts are open, who takes them, and what they cost."""
from datetime import date, datetime, timedelta

from . import rules
from .db import at


def open_slots(c, service_id: int, day: date, client_id: int, ignore: int = 0) -> list[dict]:
    svc = c.execute("SELECT * FROM service WHERE id = %s", (service_id,)).fetchone()
    if not svc:
        return []
    staff = c.execute("SELECT s.* FROM staff s JOIN staff_service x ON x.staff_id = s.id WHERE x.service_id = %s",
                      (service_id,)).fetchall()
    rooms = c.execute("SELECT * FROM resource WHERE kind = %s ORDER BY id", (svc["needs"],)).fetchall()
    busy = c.execute("SELECT staff_id, resource_id, starts, ends FROM appointment "
                     "WHERE status <> 'cancelled' AND id <> %s AND starts >= %s AND starts < %s",
                     (ignore, at(day, 0), at(day + timedelta(days=1), 0))).fetchall()
    load = {s["id"]: sum((b["ends"] - b["starts"]).seconds // 60 for b in busy if b["staff_id"] == s["id"])
            for s in staff}
    visits = c.execute("SELECT count(*) AS n FROM payment WHERE client_id = %s AND status = 'paid' AND created > %s",
                       (client_id, at(day - timedelta(days=90), 0))).fetchone()["n"]
    booked = sum((b["ends"] - b["starts"]).seconds // 60 for b in busy)
    cents, why = rules.price(svc["cents"], day, booked, visits)

    out = []
    for minute in range(rules.OPEN, rules.CLOSE - svc["minutes"] + 1, rules.STEP):
        start = at(day, 0) + timedelta(minutes=minute)
        end = start + timedelta(minutes=svc["minutes"])
        clash = [b for b in busy if b["starts"] < end and start < b["ends"]]
        who = sorted((s for s in staff if all(b["staff_id"] != s["id"] for b in clash)), key=lambda s: load[s["id"]])
        where = [r for r in rooms if all(b["resource_id"] != r["id"] for b in clash)]
        if who and where:
            out.append({"starts": start, "ends": end, "staff_id": who[0]["id"], "staff": who[0]["name"],
                        "resource_id": where[0]["id"], "resource": where[0]["name"], "cents": cents, "why": why,
                        "label": rules.when(start)})
    return out


def nearest(slots: list[dict], want: datetime) -> dict | None:
    return min(slots, key=lambda s: abs((s["starts"] - want).total_seconds()), default=None)
