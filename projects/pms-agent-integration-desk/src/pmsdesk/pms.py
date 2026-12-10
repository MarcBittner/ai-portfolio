"""Two simulated property management systems with different shapes, and one adapter for each."""

from __future__ import annotations

from datetime import datetime


class PMSError(Exception):
    def __init__(self, message: str, ambiguous: bool = False):
        super().__init__(message)
        self.ambiguous = ambiguous  # the write may have landed even though the call failed


FAULTS = {
    "none": "PMS healthy",
    "flaky": "Two 503s, then healthy",
    "lost_reply": "Write succeeds, reply is lost",
    "down": "PMS down mid-conversation",
}


class Vendor:
    def __init__(self, fault: str = "none"):
        self.fault = fault
        self.write_calls = 0
        self.keys: set[str] = set()
        self.reply_lost = False

    def read_gate(self) -> None:
        if self.fault == "down" and self.write_calls:
            raise PMSError("503 service unavailable")

    def write(self, apply, key: str | None, appends: bool = True) -> None:
        self.write_calls += 1
        if self.fault == "down":
            raise PMSError("503 service unavailable")
        if self.fault == "flaky" and self.write_calls <= 2:
            raise PMSError("503 service unavailable")
        if key is None or key not in self.keys:
            apply()
            if key is not None:
                self.keys.add(key)
        # Lose the reply on an append, where a blind retry does damage.
        if self.fault == "lost_reply" and appends and not self.reply_lost:
            self.reply_lost = True
            raise PMSError("timeout waiting for the reply", ambiguous=True)


class HarborStay(Vendor):
    """REST style: cents, ISO timestamps, honours idempotency keys."""

    name = "HarborStay API"
    idempotent = True

    def __init__(self, fault: str = "none"):
        super().__init__(fault)
        self.row = {
            "res_id": "BK-1042", "guest_name": "Sam Rivera", "unit": "Seaside Loft 3",
            "checkout_at": "2027-03-14T11:00:00", "charges": [], "work_orders": [],
        }

    def booking(self) -> dict:
        self.read_gate()
        r = self.row
        return {
            "id": r["res_id"], "guest": r["guest_name"], "property": r["unit"],
            "checkout_hour": datetime.fromisoformat(r["checkout_at"]).hour,
            "charges": [c["amount_cents"] / 100 for c in r["charges"]],
            "tickets": [w["note"] for w in r["work_orders"]],
        }

    def set_checkout(self, hour: int, key: str | None) -> None:
        self.write(lambda: self.row.update(checkout_at=f"2027-03-14T{hour:02d}:00:00"), key, appends=False)

    def add_charge(self, dollars: int, key: str | None) -> None:
        self.write(lambda: self.row["charges"].append({"amount_cents": dollars * 100}), key)

    def open_ticket(self, note: str, key: str | None) -> None:
        self.write(lambda: self.row["work_orders"].append({"note": note}), key)


class InnLedger(Vendor):
    """Legacy style: nested records, money as strings, ignores idempotency keys."""

    name = "InnLedger XML bridge"
    idempotent = False

    def __init__(self, fault: str = "none"):
        super().__init__(fault)
        self.rec = {
            "ConfirmationNo": "77-3190", "Guest": {"Last": "Okafor", "First": "Dana"},
            "RoomRef": "Cedar Cabin", "Departure": {"Date": "14/03/2027", "Time": "1000"},
            "Folio": [], "Tasks": [],
        }

    def booking(self) -> dict:
        self.read_gate()
        r = self.rec
        return {
            "id": r["ConfirmationNo"], "guest": f'{r["Guest"]["First"]} {r["Guest"]["Last"]}',
            "property": r["RoomRef"], "checkout_hour": int(r["Departure"]["Time"][:2]),
            "charges": [float(f["Amt"]) for f in r["Folio"]],
            "tickets": [t["Desc"] for t in r["Tasks"]],
        }

    def set_checkout(self, hour: int, key: str | None) -> None:
        self.write(lambda: self.rec["Departure"].update(Time=f"{hour:02d}00"), None, appends=False)

    def add_charge(self, dollars: int, key: str | None) -> None:
        self.write(lambda: self.rec["Folio"].append({"Amt": f"{dollars}.00"}), None)

    def open_ticket(self, note: str, key: str | None) -> None:
        self.write(lambda: self.rec["Tasks"].append({"Desc": note}), None)


VENDORS = {"harborstay": HarborStay, "innledger": InnLedger}
