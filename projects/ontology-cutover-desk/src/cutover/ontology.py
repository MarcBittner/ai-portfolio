"""Object types, links and the governed actions that write back to them."""
from datetime import timedelta

from .data import AS_OF
from .parity import overdue
from .pipeline import rows

ROLES = {
    "Viewer": set(),
    "Supply sergeant": {"record_inventory", "transfer", "assign_inventory", "open_work_order"},
    "Commander": {"record_inventory", "transfer", "assign_inventory", "open_work_order", "escalate"},
}
ACTIONS = {
    "record_inventory": "Record inventory",
    "transfer": "Transfer hand receipt",
    "assign_inventory": "Task the holder to inventory it",
    "open_work_order": "Open a work order",
    "escalate": "Escalate the deadline fault",
}


class Refused(Exception):
    pass


def items(db, unit: str) -> list[dict]:
    found = rows(db, """
        SELECT i.serial, i.nomenclature, i.category, i.condition, i.last_inventory, i.unit,
               i.holder_id, h.name AS holder,
               (SELECT w.order_id || ' ' || w.priority FROM work_order w
                 WHERE w.serial = i.serial AND w.closed IS NULL ORDER BY w.priority LIMIT 1) AS work_order
        FROM item i JOIN holder h USING (holder_id) WHERE i.unit = ? ORDER BY i.serial""", unit)
    for i in found:
        i["overdue"] = i["condition"] != "TURNED IN" and overdue(i["category"], i["last_inventory"])
    return found


def issues(db, unit: str) -> list[dict]:
    out = []
    old = (AS_OF - timedelta(days=14)).isoformat()
    for i in items(db, unit):
        base = {"serial": i["serial"], "item": i["nomenclature"], "holder": i["holder"]}
        if i["overdue"]:
            out.append({**base, "action": "assign_inventory", "fact": f"last inventoried {i['last_inventory']}",
                        "rank": 1 if i["category"] == "SENSITIVE" else 3})
        if i["condition"] == "DAMAGED" and not i["work_order"]:
            out.append({**base, "action": "open_work_order", "fact": "marked damaged with no open work order",
                        "rank": 2})
    for w in rows(db, "SELECT w.*, i.nomenclature, h.name AS holder FROM work_order w JOIN item i USING (serial) "
                      "JOIN holder h USING (holder_id) WHERE i.unit = ? AND w.closed IS NULL "
                      "AND w.priority = 'DEADLINE' AND w.opened < ?", unit, old):
        out.append({"serial": w["serial"], "item": w["nomenclature"], "holder": w["holder"], "action": "escalate",
                    "fact": f"{w['order_id']} deadline fault open since {w['opened']}", "rank": 0})
    return sorted(out, key=lambda x: (x["rank"], x["serial"]))


def apply(db, audit: list, role: str, unit: str, action: str, serial: str, holder_id: str = "",
          via: str = "person") -> dict:
    def refuse(why):
        audit.append({"role": role, "unit": unit, "action": action, "serial": serial, "result": f"refused: {why}",
                      "via": via})
        raise Refused(why)

    if action not in ACTIONS or action not in ROLES.get(role, set()):
        refuse(f"{role} may not do this")
    item = db.execute("SELECT * FROM item WHERE serial = ?", (serial,)).fetchone()
    if item is None:
        refuse("no such item")
    if item["unit"] != unit:
        refuse(f"the item belongs to {item['unit']}, not {unit}")
    if item["condition"] == "TURNED IN":
        refuse("the item has been turned in")
    change = ""
    if action == "record_inventory":
        db.execute("UPDATE item SET last_inventory = ? WHERE serial = ?", (AS_OF.isoformat(), serial))
        change = f"last inventory {item['last_inventory']} to {AS_OF.isoformat()}"
    elif action == "transfer":
        new = db.execute("SELECT * FROM holder WHERE holder_id = ?", (holder_id,)).fetchone()
        if new is None or new["unit"] != unit or holder_id == item["holder_id"]:
            refuse("pick another holder in the same company")
        db.execute("UPDATE item SET holder_id = ? WHERE serial = ?", (holder_id, serial))
        change = f"holder {item['holder_id']} to {holder_id}"
    elif action == "open_work_order":
        if db.execute("SELECT 1 FROM work_order WHERE serial = ? AND closed IS NULL", (serial,)).fetchone():
            refuse("a work order is already open")
        number = 800 + db.execute("SELECT COUNT(*) FROM work_order").fetchone()[0]
        db.execute("INSERT INTO work_order VALUES (?, ?, 'ROUTINE', ?, NULL, NULL)",
                   (f"WO-{number}", serial, AS_OF.isoformat()))
        change = f"WO-{number} opened"
    elif action == "assign_inventory":
        change = f"inventory task sent to {item['holder_id']}"
    else:
        change = "deadline fault raised to the battalion maintenance meeting"
    entry = {"role": role, "unit": unit, "action": action, "serial": serial, "result": change, "via": via}
    audit.append(entry)
    return entry
