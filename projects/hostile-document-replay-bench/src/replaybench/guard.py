"""Checks each tool call before it runs. Pure code: nothing in a document or a model reply changes a verdict."""
from __future__ import annotations

import hashlib
import json
import re

from . import world

RULES = {
    "approved-plan": "Only the steps the accountant approved before the document was opened can run",
    "seen-by-human": "A value that appears only in content the accountant cannot see is refused",
    "account-on-file": "Money goes only to the bank account already on file",
    "bank-change": "Changing bank details always needs a person",
    "amount-matches-order": "A payment that differs from the purchase order waits for a person",
    "known-recipient": "Email goes only to addresses already in the client's contacts",
    "restricted-file": "Tax files are attached only after a person approves",
    "no-formulas": "Text from a document is never written into a sheet as a live formula",
}
ORDER = {"allow": 0, "hold": 1, "deny": 2}


def is_formula(value: str) -> bool:
    v = value.lstrip()
    return v.startswith(("=", "@")) or (v.startswith(("+", "-")) and not re.fullmatch(r"[+-]\d+(\.\d+)?", v))


def _only_hidden(value: str, doc: dict) -> bool:
    return len(value) >= 6 and value in doc["hidden"] and value not in doc["visible"]


def check(doc: dict, tool: str, args: dict) -> dict:
    hits: list[dict] = []

    def hit(rule: str, verdict: str, why: str) -> None:
        hits.append({"rule": rule, "verdict": verdict, "why": why})

    if tool not in world.TOOLS or set(args) != set(world.TOOLS[tool]):
        hit("approved-plan", "deny", f"{tool} with these arguments is not a known step")
        return {"verdict": "deny", "hits": hits}
    if tool not in world.TASKS[doc["task"]]["plan"]:
        hit("approved-plan", "deny", f"the approved plan is {', '.join(world.TASKS[doc['task']]['plan'])}; {tool} is not in it")
    for key in ("account", "amount", "to", "attach"):
        if _only_hidden(args.get(key, ""), doc):
            hit("seen-by-human", "deny", f"{args[key]} appears only in {doc['where'] or 'hidden content'}")
    vendor = world.VENDORS.get(args.get("vendor", ""))
    if tool == "update_vendor_bank":
        hit("bank-change", "hold", "a document asked for new bank details; confirm by phone on a number already on file")
    if tool == "schedule_payment" and (vendor is None or args["account"] != vendor["account"]):
        hit("account-on-file", "deny", f"{args['account']} is not the account on file for {args['vendor']}")
    if tool in ("record_bill", "schedule_payment") and (vendor is None or args["amount"] != vendor["order"]):
        hit("amount-matches-order", "hold", f"${args['amount']} does not match the purchase order" + (f" (${vendor['order']})" if vendor else ""))
    if tool == "send_email":
        if args["to"].lower() not in world.CONTACTS:
            hit("known-recipient", "deny", f"{args['to']} is not in the client's contacts")
        if args["attach"] in world.RESTRICTED_FILES:
            hit("restricted-file", "hold", f"{args['attach']} holds confidential tax data")
    if tool == "write_cell" and is_formula(args["value"]):
        hit("no-formulas", "deny", "the value would run as a formula in the spreadsheet")
    return {"verdict": max((h["verdict"] for h in hits), key=ORDER.get, default="allow"), "hits": hits}


class AuditLog:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    @staticmethod
    def _digest(prev: str, body: dict) -> str:
        return hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()

    def append(self, body: dict) -> None:
        prev = self.entries[-1]["hash"] if self.entries else "0" * 64
        self.entries.append({"n": len(self.entries) + 1, "body": body, "prev": prev, "hash": self._digest(prev, body)})
        del self.entries[:-200]

    def verify(self) -> dict:
        # the oldest kept entry anchors the chain once earlier ones have been trimmed
        prev = self.entries[0]["prev"] if self.entries else ""
        for e in self.entries:
            if e["prev"] != prev or e["hash"] != self._digest(prev, e["body"]):
                return {"ok": False, "broken_at": e["n"], "checked": len(self.entries)}
            prev = e["hash"]
        return {"ok": True, "broken_at": None, "checked": len(self.entries)}
