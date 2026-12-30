"""Measures waiting with SQL and checks open items with plain rules. No model is called."""

import csv
import io
import sqlite3
from datetime import datetime

from .data import FLOWS, QUEUES, WEEKS, history

SQL = """SELECT step,
       COUNT(*)                                              AS items,
       SUM((julianday(started) - julianday(ready)) * 24)     AS wait_hours,
       SUM((julianday(done) - julianday(started)) * 24)      AS busy_hours,
       SUM(returned)                                         AS sent_back
FROM events
GROUP BY step
ORDER BY wait_hours DESC"""

MAX_CSV = 200_000
MAX_ROWS = 2000
COLUMNS = ["item", "step", "ready", "started", "done"]


class BadInput(ValueError):
    def __init__(self, field: str, message: str, row: int | None = None):
        super().__init__(message)
        self.detail = {"field": field, "row": row, "message": message}


def measure(rows: list[dict]) -> dict:
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE events(item TEXT, step TEXT, ready TEXT, started TEXT, done TEXT, returned INT)")
    db.executemany(
        "INSERT INTO events VALUES (?,?,?,?,?,?)",
        [(r["item"], r["step"], r["ready"].isoformat(), r["started"].isoformat(),
          r["done"].isoformat(), r["returned"]) for r in rows],
    )
    found = db.execute(SQL).fetchall()
    db.close()
    total = sum(f[2] for f in found)
    steps = [{"step": s, "items": n, "wait_hours": round(w, 1), "avg_wait_hours": round(w / n, 1),
              "busy_hours": round(b, 1), "sent_back": r,
              "share": round(w / total, 3) if total else 0.0} for s, n, w, b, r in found]
    return {"steps": steps, "slowest": steps[0]["step"] if total else None, "sql": SQL,
            "items": len({r["item"] for r in rows})}


def measure_flow(flow_id: str) -> dict:
    return measure(history(flow_id))


def parse_log(text: str) -> list[dict]:
    if len(text) > MAX_CSV:
        raise BadInput("csv", "The log is larger than 200 KB.")
    reader = csv.DictReader(io.StringIO(text.strip()), skipinitialspace=True)
    missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
    if missing:
        raise BadInput(missing[0], f"The first line needs these columns: {','.join(COLUMNS)}.", 1)
    rows = []
    for number, raw in enumerate(reader, start=2):
        if len(rows) >= MAX_ROWS:
            raise BadInput("csv", f"The log has more than {MAX_ROWS} rows.", number)
        row = {}
        for field in ("item", "step"):
            row[field] = (raw.get(field) or "").strip()
            if not row[field]:
                raise BadInput(field, f"Row {number}: {field} is empty.", number)
        for field in ("ready", "started", "done"):
            try:
                row[field] = datetime.fromisoformat((raw.get(field) or "").strip()).replace(tzinfo=None)
            except ValueError:
                raise BadInput(field, f"Row {number}: {field} is not a time like 2026-11-02 09:30.",
                               number) from None
        if row["started"] < row["ready"]:
            raise BadInput("started", f"Row {number}: started is before ready.", number)
        if row["done"] < row["started"]:
            raise BadInput("done", f"Row {number}: done is before started.", number)
        back = (raw.get("returned") or "0").strip()
        if back not in ("0", "1"):
            raise BadInput("returned", f"Row {number}: returned is 0 or 1.", number)
        row["returned"] = int(back)
        rows.append(row)
    if not rows:
        raise BadInput("csv", "The log has no rows under the first line.")
    return rows


def check(flow_id: str, record: dict, seen: set) -> list[str]:
    """Reasons a person has to look; empty means the item can move on."""
    why = []
    if flow_id == "invoices":
        if not record["po"]:
            why.append("No purchase order on the invoice")
        else:
            if record["vendor"] != record["po_vendor"]:
                why.append(f"The purchase order is for {record['po_vendor']}")
            if record["amount"] != record["po_amount"]:
                why.append(f"Invoice ${record['amount']} but purchase order ${record['po_amount']}")
        key = (record["vendor"], record["po"], record["amount"])
        twice = "Same vendor, order and amount as an earlier invoice"
    elif flow_id == "onboarding":
        if not record["license_no"]:
            why.append("License number is missing")
        if record["license_expires"] < record["start_date"]:
            why.append(f"License ends {record['license_expires']}, before the start date")
        if record["background_check"] != "clear":
            why.append("Background check is not clear yet")
        if not record["work_eligibility"]:
            why.append("Work eligibility form is missing")
        key = (record["person"],)
        twice = "A second packet for the same person"
    else:
        for field, label in (("insurance_id", "Insurance member number"), ("reason", "Reason for visit"),
                             ("referrer", "Referring clinic")):
            if not record[field]:
                why.append(f"{label} is missing")
        key = (record["patient"], record["birth_date"])
        twice = "Same patient and birth date as an earlier referral"
    if key in seen:
        why.append(twice)
    seen.add(key)
    return why


def run_queue(flow_id: str) -> dict:
    seen: set = set()
    cleared, held = [], []
    for record in QUEUES[flow_id]():
        why = check(flow_id, record, seen)
        (held if why else cleared).append({**record, "why": why})
    return {"cleared": cleared, "held": held}


def impact(flow_id: str, minutes_per_held: float) -> dict:
    """A projection: held items wait as before, cleared items no longer wait at this step."""
    slow = next(s for s in measure_flow(flow_id)["steps"] if s["step"] == FLOWS[flow_id]["slow"])
    queue = run_queue(flow_id)
    share = len(queue["held"]) / (len(queue["held"]) + len(queue["cleared"]))
    per_week = slow["items"] / WEEKS
    return {
        "step": slow["step"],
        "items_per_week": round(per_week, 1),
        "held_share": round(share, 3),
        "wait_before": slow["avg_wait_hours"],
        "wait_after": round(slow["avg_wait_hours"] * share, 1),
        "hands_on_before": round(slow["busy_hours"] / WEEKS, 1),
        "hands_on_after": round(per_week * share * minutes_per_held / 60, 1),
    }


def handoff(flow_id: str, decisions: dict[str, str]) -> dict:
    """What would be written to the destination system. Undecided items are never sent."""
    queue = run_queue(flow_id)
    held = {r["id"]: r for r in queue["held"]}
    for item, choice in decisions.items():
        if item not in held:
            raise BadInput("decisions", f"{item} is not waiting for a decision.")
        if choice not in ("approve", "return"):
            raise BadInput("decisions", f"{item}: the choice is approve or return.")
    send = [{"id": r["id"], "approved_by": "rule"} for r in queue["cleared"]]
    send += [{"id": i, "approved_by": "person"} for i, c in decisions.items() if c == "approve"]
    messages = [{"id": i, "text": f"{i} is back with you: {'; '.join(held[i]['why'])}. "
                                  "Please fix this and send it again."}
                for i, c in decisions.items() if c == "return"]
    return {"target": FLOWS[flow_id]["target"], "records": send, "messages": messages,
            "undecided": [i for i in held if i not in decisions]}
