"""Repair-order math and board checks. All money is integer cents; the model never computes a figure."""
import re

LABOR_RATE = 16500
SUPPLIES_PCT = 5
SUPPLIES_CAP = 3500
TAX_BP = 825
STALE_HOURS = 4
STAGES = ["estimate", "sent", "approved", "in-work", "ready", "paid"]

ORDERS = [
    {"id": "RO-1041", "vehicle": "2017 Honda CR-V, 88k mi", "stage": "sent", "hours_since_sent": 1,
     "concern": "Grinding noise when braking",
     "lines": [
         {"id": "L1", "kind": "labor", "desc": "Front pads and rotors", "hours": 1.5},
         {"id": "L2", "kind": "part", "desc": "Front pad set", "qty": 1, "unit": 6899},
         {"id": "L3", "kind": "part", "desc": "Front rotor", "qty": 2, "unit": 8450},
     ], "approved": [], "worked": [], "paid": False,
     "expect": {"total": 51851, "flags": []}},
    {"id": "RO-1042", "vehicle": "2015 Ford F-150, 132k mi", "stage": "sent", "hours_since_sent": 6,
     "concern": "Check engine light, rough idle",
     "lines": [
         {"id": "L1", "kind": "labor", "desc": "Diagnose misfire", "hours": 1.0},
         {"id": "L2", "kind": "labor", "desc": "Replace ignition coils", "hours": 1.2},
         {"id": "L3", "kind": "part", "desc": "Ignition coil", "qty": 6, "unit": 4475},
     ], "approved": [], "worked": [], "paid": False,
     "expect": {"total": 67329, "flags": ["F2"]}},
    {"id": "RO-1043", "vehicle": "2019 Toyota Camry, 54k mi", "stage": "in-work", "hours_since_sent": 3,
     "concern": "Oil service, customer also asked about a squeak",
     "lines": [
         {"id": "L1", "kind": "labor", "desc": "Oil and filter service", "hours": 0.5},
         {"id": "L2", "kind": "part", "desc": "Synthetic oil and filter kit", "qty": 1, "unit": 4299},
         {"id": "L3", "kind": "labor", "desc": "Replace serpentine belt", "hours": 0.8},
         {"id": "L4", "kind": "part", "desc": "Serpentine belt", "qty": 1, "unit": 3850},
     ], "approved": ["L1", "L2"], "worked": ["L1", "L2", "L3", "L4"], "paid": False,
     "expect": {"total": 13349, "flags": ["F1"]}},
    {"id": "RO-1044", "vehicle": "2012 Subaru Outback, 161k mi", "stage": "ready", "hours_since_sent": 9,
     "concern": "Coolant leak",
     "lines": [
         {"id": "L1", "kind": "labor", "desc": "Replace water pump", "hours": 3.1},
         {"id": "L2", "kind": "part", "desc": "Water pump kit", "qty": 1, "unit": 18900},
         {"id": "L3", "kind": "part", "desc": "Coolant, 2 gal", "qty": 2, "unit": 2499},
         {"id": "L4", "kind": "labor", "desc": "Replace timing belt (recommended)", "hours": 2.0},
     ], "approved": ["L1", "L2", "L3"], "worked": ["L1", "L2", "L3"], "paid": False,
     "expect": {"total": 79787, "flags": ["F3", "F4"]}},
    {"id": "RO-1045", "vehicle": "2020 Chevrolet Equinox, 41k mi", "stage": "paid", "hours_since_sent": 26,
     "concern": "Tire rotation and alignment",
     "lines": [
         {"id": "L1", "kind": "labor", "desc": "Rotate tires", "hours": 0.4},
         {"id": "L2", "kind": "labor", "desc": "Four-wheel alignment", "hours": 1.0},
     ], "approved": ["L1", "L2"], "worked": ["L1", "L2"], "paid": True,
     "expect": {"total": 24350, "flags": []}},
]
BY_ID = {o["id"]: o for o in ORDERS}

FLAGS = {
    "F1": ("block", "Work done on lines the customer has not approved",
           "Stop and get approval for the extra lines before they go on the invoice."),
    "F2": ("review", f"Estimate sent over {STALE_HOURS} hours ago with no answer",
           "Follow up with the customer; the bay is waiting on this car."),
    "F3": ("review", "Car is ready but the invoice is unpaid",
           "Send the payment link with the pickup notice."),
    "F4": ("info", "Declined recommended work",
           "Log it for a follow-up reminder at the next visit."),
}


def line_cents(line: dict) -> int:
    if line["kind"] == "labor":
        return round(line["hours"] * LABOR_RATE)
    return line["qty"] * line["unit"]


def totals(lines: list[dict]) -> dict:
    labor = sum(line_cents(x) for x in lines if x["kind"] == "labor")
    parts = sum(line_cents(x) for x in lines if x["kind"] == "part")
    supplies = min(labor * SUPPLIES_PCT // 100, SUPPLIES_CAP)
    tax = (parts + supplies) * TAX_BP // 10000
    return {"labor": labor, "parts": parts, "supplies": supplies, "tax": tax,
            "total": labor + parts + supplies + tax}


def review(order: dict) -> dict:
    lines = order["lines"]
    approved = set(order["approved"])
    billable = [x for x in lines if x["id"] in approved] if approved else lines
    t = totals(billable)
    flags = []
    if set(order["worked"]) - approved:
        flags.append("F1")
    if order["stage"] == "sent" and order["hours_since_sent"] > STALE_HOURS:
        flags.append("F2")
    if order["stage"] == "ready" and not order["paid"]:
        flags.append("F3")
    if approved and order["stage"] in ("ready", "paid") and set(x["id"] for x in lines) - approved:
        flags.append("F4")
    sev = [FLAGS[f][0] for f in flags]
    status = "block" if "block" in sev else "review" if "review" in sev else "ok"
    return {
        "id": order["id"], "status": status,
        "lines": [{**x, "cents": line_cents(x), "approved": x["id"] in approved,
                   "worked": x["id"] in order["worked"]} for x in lines],
        "totals": t, "basis": "approved lines" if approved else "full estimate",
        "flags": [{"id": f, "sev": FLAGS[f][0], "what": FLAGS[f][1], "next": FLAGS[f][2]} for f in flags],
    }


def money(c: int) -> str:
    return f"${c // 100:,}.{c % 100:02d}"


def offline_text(order: dict, res: dict) -> str:
    t = res["totals"]
    if res["status"] == "block":
        extra = [x["desc"] for x in res["lines"] if x["worked"] and not x["approved"] and x["kind"] == "labor"]
        return (f"Hi, this is the shop about your {order['vehicle'].split(',')[0]}. The tech also did work you "
                f"have not approved yet: {', '.join(extra).lower()}. Your approved estimate is {money(t['total'])} "
                "and nothing extra is billed until you reply YES or call us.")
    if order["stage"] in ("ready", "paid"):
        return (f"Your {order['vehicle'].split(',')[0]} is ready. Total due is {money(t['total'])}; "
                "you can pay from the link in this message before pickup.")
    return (f"Your estimate for the {order['vehicle'].split(',')[0]} ({order['concern'].lower()}) is "
            f"{money(t['total'])} including tax. Reply YES to approve and we will get started.")


SYSTEM = (
    "You write short text messages from an auto repair shop to a customer. Plain words, no jargon, at most 3 "
    "sentences. Use only the dollar figures given, written exactly as given. Never invent a price."
)


def build_prompt(order: dict, res: dict) -> str:
    t = res["totals"]
    lines = "; ".join(f"{x['desc']} {money(x['cents'])}" for x in res["lines"]
                      if x["approved"] or res["basis"] == "full estimate")
    extra = "; ".join(x["desc"] for x in res["lines"] if x["worked"] and not x["approved"] and x["kind"] == "labor")
    goal = {"block": "ask the customer to approve the extra work before it is billed",
            "review": "nudge the customer to approve or pay",
            "ok": "share the estimate and ask for approval"}[res["status"]]
    return (f"Vehicle: {order['vehicle']}. Concern: {order['concern']}. Stage: {order['stage']}.\n"
            f"Approved or quoted lines: {lines}.\n"
            + (f"Extra work done without approval, not billed: {extra}.\n" if extra else "")
            + f"Total {money(t['total'])}.\nGoal: {goal}. Say the total {money(t['total'])} exactly.")


AMOUNT = re.compile(r"\$\s?(\d{1,3}(?:,\d{3})*|\d+)(?:\.(\d{2}))?")


def verify_text(text: str, res: dict) -> dict:
    allowed = set(res["totals"].values()) | {x["cents"] for x in res["lines"]}
    found = []
    for whole, cents in AMOUNT.findall(text):
        found.append(int(whole.replace(",", "")) * 100 + int(cents or 0))
    bad = [money(c) for c in found if c not in allowed]
    if bad:
        return {"valid": False, "reason": "states a figure the code did not compute: " + ", ".join(bad)}
    if res["totals"]["total"] not in found:
        return {"valid": False, "reason": "does not state the computed total " + money(res["totals"]["total"])}
    return {"valid": True, "reason": "every dollar figure matches the computed estimate"}
