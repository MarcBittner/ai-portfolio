"""Shop-floor actions. A refused action is written to the history too."""
import sqlite3

from . import ledger, rules

PEOPLE = {"TECH-14": "technician", "TECH-22": "technician", "QA-03": "inspector"}


class Refused(Exception):
    pass


def refuse(c: sqlite3.Connection, badge: str, action: str, serial: str | None, reason: str):
    ledger.append(c, badge, f"{action}_refused", serial, reason=reason)
    raise Refused(reason)


def _unit(c, serial, badge, action):
    u = c.execute("SELECT * FROM units WHERE serial=?", (serial,)).fetchone()
    if not u:
        raise KeyError(serial)
    if u["released_by"]:
        refuse(c, badge, action, serial, f"{serial} is released. Its record is closed.")


def _inspector(c, badge, action, serial):
    if PEOPLE.get(badge) != "inspector":
        refuse(c, badge, action, serial, f"{badge} is not an inspector. Sign in as QA-03.")


def install(c: sqlite3.Connection, serial: str, lot_no: str, badge: str) -> None:
    _unit(c, serial, badge, "install")
    lot = c.execute("SELECT l.*, p.rev AS current, p.name, p.eco FROM lots l JOIN parts p USING (pn) WHERE lot=?",
                    (lot_no,)).fetchone()
    if not lot:
        refuse(c, badge, "install", serial, f"Lot {lot_no} was never received.")
    if lot["status"] != "accepted":
        refuse(c, badge, "install", serial, f"Lot {lot_no} is {lot['status'].replace('_', ' ')}. Do not install.")
    if lot["rev"] != lot["current"]:
        refuse(c, badge, "install", serial,
               f"{lot['name']} rev {lot['rev']} is superseded. {lot['eco']} requires rev {lot['current']}.")
    if c.execute("SELECT 1 FROM installs WHERE serial=? AND pn=?", (serial, lot["pn"])).fetchone():
        refuse(c, badge, "install", serial, f"{lot['name']} is already installed on {serial}.")
    c.execute("INSERT INTO installs VALUES (?,?,?)", (serial, lot["pn"], lot_no))
    ledger.append(c, badge, "install", serial, pn=lot["pn"], lot=lot_no, rev=lot["rev"])


def sign(c: sqlite3.Connection, serial: str, seq: int, badge: str, value: float | None = None) -> dict:
    _unit(c, serial, badge, "sign")
    s = c.execute("SELECT * FROM steps WHERE serial=? AND seq=?", (serial, seq)).fetchone()
    if not s:
        raise KeyError(f"{serial} step {seq}")
    if s["signed_by"]:
        refuse(c, badge, "sign", serial, f"Step {seq} is already signed.")
    if c.execute("SELECT 1 FROM steps WHERE serial=? AND seq<? AND signed_by IS NULL", (serial, seq)).fetchone():
        refuse(c, badge, "sign", serial, f"Sign the steps before step {seq} first.")
    if c.execute("SELECT 1 FROM ncrs WHERE serial=? AND seq=? AND disposition IS NULL", (serial, seq)).fetchone():
        refuse(c, badge, "sign", serial, f"Step {seq} has an open NCR. An inspector must disposition it.")
    if s["kind"] == "inspect":
        _inspector(c, badge, "sign", serial)
        if c.execute("SELECT 1 FROM steps WHERE serial=? AND signed_by=?", (serial, badge)).fetchone():
            refuse(c, badge, "sign", serial, "An inspector cannot inspect work they signed themselves.")
    if s["kind"] == "torque":
        if value is None:
            refuse(c, badge, "sign", serial, "Enter the measured torque.")
        if not s["lo"] <= value <= s["hi"]:
            ncr = c.execute("INSERT INTO ncrs (serial, seq, value, opened_by) VALUES (?,?,?,?)",
                            (serial, seq, value, badge)).lastrowid
            c.execute("UPDATE steps SET value=? WHERE serial=? AND seq=?", (value, serial, seq))
            ledger.append(c, badge, "ncr_opened", serial, ncr=ncr, step=seq, value=value, lo=s["lo"], hi=s["hi"])
            return {"ncr": ncr}
    c.execute("UPDATE steps SET signed_by=?, value=? WHERE serial=? AND seq=?", (badge, value, serial, seq))
    ledger.append(c, badge, "step_signed", serial, step=seq, value=value)
    return {"ncr": None}


def disposition(c: sqlite3.Connection, ncr_id: int, badge: str, choice: str, reason: str) -> None:
    n = c.execute("SELECT * FROM ncrs WHERE id=?", (ncr_id,)).fetchone()
    if not n:
        raise KeyError(f"NCR-{ncr_id}")
    _inspector(c, badge, "disposition", n["serial"])
    if n["disposition"]:
        refuse(c, badge, "disposition", n["serial"], f"NCR-{ncr_id} is already closed.")
    if len(reason.strip()) < 10:
        refuse(c, badge, "disposition", n["serial"], "Write the engineering reason (at least 10 characters).")
    c.execute("UPDATE ncrs SET disposition=?, reason=?, closed_by=? WHERE id=?", (choice, reason, badge, ncr_id))
    if choice == "rework":
        c.execute("UPDATE steps SET value=NULL WHERE serial=? AND seq=?", (n["serial"], n["seq"]))
    else:
        c.execute("UPDATE steps SET signed_by=? WHERE serial=? AND seq=?", (badge, n["serial"], n["seq"]))
    ledger.append(c, badge, "ncr_closed", n["serial"], ncr=ncr_id, disposition=choice, reason=reason)


def release(c: sqlite3.Connection, serial: str, badge: str) -> None:
    _unit(c, serial, badge, "release")
    _inspector(c, badge, "release", serial)
    why = rules.blockers(c, serial)
    if why:
        refuse(c, badge, "release", serial, "; ".join(why))
    c.execute("UPDATE units SET released_by=? WHERE serial=?", (badge, serial))
    ledger.append(c, badge, "released", serial)


def quarantine(c: sqlite3.Connection, lot_no: str, badge: str) -> None:
    lot = c.execute("SELECT status FROM lots WHERE lot=?", (lot_no,)).fetchone()
    if not lot:
        raise KeyError(lot_no)
    _inspector(c, badge, "quarantine", None)
    if lot["status"] == "quarantined":
        refuse(c, badge, "quarantine", None, f"Lot {lot_no} is already quarantined.")
    c.execute("UPDATE lots SET status='quarantined' WHERE lot=?", (lot_no,))
    ledger.append(c, badge, "lot_quarantined", None, lot=lot_no, units=where_used(c, lot_no))


def where_used(c: sqlite3.Connection, lot_no: str) -> list[str]:
    return [r["serial"] for r in c.execute("SELECT serial FROM installs WHERE lot=? ORDER BY serial", (lot_no,))]
