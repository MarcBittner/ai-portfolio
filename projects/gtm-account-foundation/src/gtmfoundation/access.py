"""Masking by role, change requests with segregation of duties, and a hash-chained audit trail."""

import hashlib
import json
from pathlib import Path

POLICY = json.loads((Path(__file__).parent / "access.json").read_text())


class Denied(Exception):
    pass


def mask(role: str, rows: list[dict]) -> list[dict]:
    rules = POLICY["roles"][role]
    hidden = ([] if rules["see_pii"] else POLICY["pii_columns"]) + (
        [] if rules["see_money"] else POLICY["money_columns"])
    return [{k: ("masked" if k in hidden and v is not None else v) for k, v in row.items()} for row in rows]


class Ledger:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    def add(self, who: str, what: str) -> None:
        previous = self.entries[-1]["hash"] if self.entries else ""
        entry = {"n": len(self.entries) + 1, "who": who, "what": what}
        entry["hash"] = self._hash(previous, entry)
        self.entries.append(entry)

    @staticmethod
    def _hash(previous: str, entry: dict) -> str:
        body = json.dumps([previous, entry["n"], entry["who"], entry["what"]])
        return hashlib.sha256(body.encode()).hexdigest()[:16]

    def broken_at(self) -> int | None:
        previous = ""
        for entry in self.entries:
            if entry["hash"] != self._hash(previous, entry):
                return entry["n"]
            previous = entry["hash"]
        return None


class Changes:
    def __init__(self, ledger: Ledger) -> None:
        self.ledger = ledger
        self.items: list[dict] = []
        self.request("Ana", "Grant finance read access to contacts")

    def request(self, who: str, what: str) -> dict:
        if who not in POLICY["people"]:
            raise Denied("Unknown person.")
        item = {"id": len(self.items) + 1, "what": what, "requested_by": who, "status": "waiting", "decided_by": None}
        self.items.append(item)
        self.ledger.add(who, f"requested change {item['id']}: {what}")
        return item

    def approve(self, change_id: int, who: str) -> dict:
        item = next((c for c in self.items if c["id"] == change_id), None)
        if item is None or item["status"] != "waiting":
            raise Denied("That change is not waiting for approval.")
        reason = None
        if who == item["requested_by"]:
            reason = "Segregation of duties: you cannot approve your own change."
        elif POLICY["people"].get(who) not in POLICY["approvers"]:
            reason = "Only a data engineer or finance can approve a change."
        if reason:
            self.ledger.add(who, f"blocked from approving change {change_id}: {reason}")
            raise Denied(reason)
        item.update(status="approved", decided_by=who)
        self.ledger.add(who, f"approved change {change_id}")
        return item
