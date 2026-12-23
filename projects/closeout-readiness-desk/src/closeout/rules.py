"""Invoice readiness is computed from the records every time; nobody can type "ready" into a project."""
from datetime import date

from .data import DOCS


def money(n: int) -> str:
    return f"${n:,.0f}"


def blockers(p: dict) -> list[dict]:
    out = []

    def add(code, kind, text, who, action):
        out.append({"code": code, "kind": kind, "text": text, "who": who, "action": action})

    for d in p["required"]:
        if d not in p["received"]:
            who = p["rep"] if d in ("delivery", "test_report", "commissioning", "inspection") else p["manager"]
            add(f"doc:{d}", "Missing document", f"{DOCS[d]} is not on file", who, "Attach document")
    insp = p["inspection"]
    if "inspection" in p["received"]:
        for i, item in enumerate(insp["open_items"]):
            add(f"item:{i}", "Inspection", f"Inspection item still open: {item}", p["rep"], "Close item")
        if not insp["signed_by"]:
            add("sign", "Inspection", "Inspection report is not signed off", p["rep"], "Record sign-off")
    if "test_report" in p["received"] and p["report_serial"] != p["serial"]:
        add("serial", "Data mismatch",
            f"Test report shows serial {p['report_serial']}, the order shows {p['serial']}",
            p["rep"], "Attach corrected report")
    approved = sum(c["amount"] for c in p["change_orders"] if c["status"] == "approved")
    expected = p["po_amount"] + approved
    if p["order_amount"] != expected:
        add("total", "Data mismatch",
            f"Order total is {money(p['order_amount'])}; purchase order plus approved changes is {money(expected)}",
            "Platform Administrator", "Correct order total")
    for c in p["change_orders"]:
        if c["status"] == "pending":
            add(f"co:{c['number']}", "Change order",
                f"{c['number']} ({money(c['amount'])}) is waiting for customer approval: {c['title']}",
                p["manager"], "Record approval")
    for i, a in enumerate(p["actions"]):
        if a["blocks_billing"] and not a["done"]:
            add(f"action:{i}", "Commissioning", f"Commissioning action open: {a['text']}", a["owner"], "Mark done")
    return out


def status(p: dict, found: list[dict] | None = None) -> str:
    if p["stage"] != "open":
        return p["stage"].title()
    return "Blocked" if (blockers(p) if found is None else found) else "Ready to invoice"


def view(p: dict) -> dict:
    found = blockers(p) if p["stage"] == "open" else []
    age = (date.today() - date.fromisoformat(p["manufactured"])).days
    return {**p, "status": status(p, found), "blockers": found, "age_days": age,
            "documents": [{"code": d, "name": DOCS[d], "received": d in p["received"]} for d in p["required"]]}


def summary(projects: list[dict]) -> dict:
    views = [view(p) for p in projects]
    totals = {s: {"count": 0, "value": 0} for s in ("Ready to invoice", "Blocked", "Invoiced", "Closed")}
    kinds: dict[str, int] = {}
    for v in views:
        totals[v["status"]]["count"] += 1
        totals[v["status"]]["value"] += v["order_amount"]
        for k in {b["kind"] for b in v["blockers"]}:
            kinds[k] = kinds.get(k, 0) + v["order_amount"]
    return {"totals": totals, "held_by": sorted(kinds.items(), key=lambda kv: -kv[1])}


def chase_note(p: dict) -> str:
    found = blockers(p)
    if not found:
        return f"{p['id']} {p['customer']}: nothing is holding this project. It can be released to invoicing."
    by_owner: dict[str, list[str]] = {}
    for b in found:
        by_owner.setdefault(b["who"], []).append(b["text"])
    subject = (f"Subject: {p['id']} {p['customer']}: {len(found)} item(s) holding the invoice "
               f"({money(p['order_amount'])})")
    lines = [subject, ""]
    for who, items in by_owner.items():
        lines += [f"{who}:"] + [f"  - {t}" for t in items] + [""]
    lines.append("Please send what you have or a date for it. Thank you.")
    return "\n".join(lines)
