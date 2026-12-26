"""Coverage and payment. Plain arithmetic in cents: no model takes part in a decision."""
from datetime import date

from .sample import OVERLAP, PARTS, PLANS

WAITING_DAYS, WAITING_MILES = 30, 1000
AUTHORITY = 250000
DOUBTFUL = {"sludge": "missed oil changes", "overheated": "driving on after it overheated",
            "collision": "a collision"}
ASKABLE = ("contract", "vin8", "repair_order", "odometer", "cause", "labor_rate", "work_started")

FAILED = {"identity": "The VIN does not match the contract", "status": "The contract is not active",
          "term": "The contract has ended", "mileage": "The vehicle is over the mileage limit",
          "waiting": "The waiting period is not over", "history": "The mileage is lower than the last reading on file",
          "prior": "Work started before an authorization", "cause": "The cause may not be a breakdown"}

CLAUSES = {
    "2(a)": "The contract covers one vehicle, named by its VIN.",
    "2(b)": "The contract must be active on the day of the call.",
    "2(c)": "Cover ends on the end date or at the mileage limit, whichever comes first.",
    "2(d)": f"Cover begins after {WAITING_DAYS} days and {WAITING_MILES:,} miles.",
    "2(e)": "A mileage below the last reading on file is reviewed by a person.",
    "3(a)": "A listed part is paid at labor guide hours, up to the labor rate limit, and up to list price.",
    "3(b)": "A part that the plan does not list is not paid.",
    "3(c)": "A wear item is paid when it is replaced together with the covered part it runs with. "
            "Hours that both guide times contain are paid once.",
    "4(a)": "Damage from missed maintenance, overheating or a collision is reviewed by a person.",
    "4(b)": "Maintenance items are not paid.",
    "4(c)": "A wear item on its own is not paid.",
    "5(a)": "Work done before an authorization is not paid.",
    "7": "The deductible comes off once per visit. All claims together pay no more than the vehicle's value.",
    "8": f"An inspector sees the vehicle before more than ${AUTHORITY // 100:,} is authorized.",
}


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def labor(hours: float, rate: int) -> int:
    return round(round(hours * 100) * rate / 100)


def _checks(r: dict, c: dict, today: date) -> list[dict]:
    odo = r["odometer"]
    covered_days = (today - c["start"]).days
    out = [("identity", "VIN matches the contract", r["vin8"] == c["vin8"], "refer", "2(a)",
            f"Shop said {r['vin8']}, contract has {c['vin8']}"),
           ("status", "Contract is active", c["status"] == "active", "deny", "2(b)", f"Status: {c['status']}"),
           ("term", "Inside the contract dates", today <= c["end"], "deny", "2(c)", f"Ends {c['end']:%b %d, %Y}")]
    if odo is not None:
        out += [("mileage", "Within the mileage limit", odo <= c["max_odometer"], "deny", "2(c)",
                 f"{odo:,} of {c['max_odometer']:,} miles")]
    waited = covered_days >= WAITING_DAYS and (odo is None or odo - c["start_odometer"] >= WAITING_MILES)
    # An odometer below the last reading cannot prove or disprove the waiting period.
    backward = odo is not None and odo < c["last_odometer"]
    if not (backward and covered_days >= WAITING_DAYS):
        miles = "" if odo is None else f", {odo - c['start_odometer']:,} miles"
        out += [("waiting", "Waiting period is over", waited, "deny", "2(d)",
                 f"{covered_days} days{miles} since the start; needs {WAITING_DAYS} days and {WAITING_MILES:,} miles")]
    if odo is not None:
        out += [("history", "Mileage fits the history", not backward, "refer", "2(e)",
                 f"Last reading on file {c['last_odometer']:,}, shop says {odo:,}")]
    if r["work_started"] is not None:
        out += [("prior", "Work has not started", not r["work_started"], "deny", "5(a)",
                 "Repairs need an authorization first")]
    if r["cause"] is not None:
        out += [("cause", "Cause is a breakdown", r["cause"] not in DOUBTFUL, "refer", "4(a)",
                 f"The call points to {DOUBTFUL[r['cause']]}" if r["cause"] in DOUBTFUL else "Part failed in normal use")]
    return [dict(zip(("key", "label", "ok", "otherwise", "clause", "detail"), x, strict=True)) for x in out]


def _lines(r: dict, c: dict) -> list[dict]:
    asked = [x for x in r["lines"] if x["part"]]
    direct = {x["part"] for x in asked if PARTS[x["part"]]["group"] in PLANS[c["plan"]]["covers"]}
    rate = min(r["labor_rate"], c["rate_cap"])
    out, approved = [], []
    # Covered parts first, so that the overlap always comes off the part that rides along.
    for x in sorted(asked, key=lambda x: x["part"] not in direct):
        p = PARTS[x["part"]]
        row = {"part": x["part"], "name": p["name"], "asked": labor(x["hours"], r["labor_rate"]) + x["price"],
               "hours": x["hours"], "hours_paid": 0, "paid": 0, "notes": []}
        partner = p.get("with")
        if x["part"] in direct or partner in direct:
            hours = min(x["hours"], p["guide"])
            if x["part"] in direct:
                row |= {"status": "approved", "clause": "3(a)", "why": f"Listed under {c['plan']}"}
            else:
                row |= {"status": "approved", "clause": "3(c)",
                        "why": f"Wear item, covered because the {PARTS[partner]['name'].lower()} is replaced"}
            if x["hours"] > p["guide"]:
                row["notes"].append(f"Labor guide allows {p['guide']} h, not {x['hours']} h")
            overlap = sum(OVERLAP.get(frozenset((x["part"], other)), 0) for other in approved)
            if overlap:
                hours = max(0, hours - overlap)
                row["notes"].append(f"{overlap} h overlap is already paid on the other line")
            if r["labor_rate"] > rate:
                row["notes"].append(f"Labor paid at {money(rate)} an hour, not {money(r['labor_rate'])}")
            if x["price"] > p["list"]:
                row["notes"].append(f"Part paid at list price {money(p['list'])}, not {money(x['price'])}")
            row["hours_paid"] = round(hours, 2)
            row["paid"] = labor(hours, rate) + min(x["price"], p["list"])
            approved.append(x["part"])
        else:
            why = {"maintenance": ("4(b)", "Maintenance item, never covered"),
                   "wear": ("4(c)", "Wear item, and no covered part brings it in")}.get(
                       p["group"], ("3(b)", f"Not on the {c['plan']} list"))
            row |= {"status": "denied", "clause": why[0], "why": why[1]}
        out.append(row)
    order = [x["part"] for x in asked]
    return sorted(out, key=lambda row: order.index(row["part"]))


def adjudicate(r: dict, c: dict | None, prior: list[dict], today: date) -> dict:
    """r: what was heard. c: the contract. prior: authorizations already saved for this repair order."""
    d = {"outcome": "ask", "reason": "", "clause": "", "missing": [], "checks": [], "lines": [], "asked": 0,
         "subtotal": 0, "deductible": 0, "total": 0, "existing": None,
         "contract": r["contract"], "repair_order": r["repair_order"]}

    def end(outcome: str, reason: str, clause: str = "") -> dict:
        return d | {"outcome": outcome, "reason": reason, "clause": clause}

    d["missing"] = [f for f in ASKABLE if r[f] is None]
    if not r["lines"] or any(x["part"] is None for x in r["lines"]):
        d["missing"].append("part")
    if c is None:
        d["missing"] = d["missing"] if r["contract"] is None else ["contract"]
        return end("ask", "No contract found under that number")
    if r["vin8"] is None:
        return end("ask", "The shop has not given the VIN")

    d["checks"] = _checks(r, c, today)
    if r["labor_rate"] is not None:
        d["lines"] = _lines(r, c)
        d["asked"] = sum(x["asked"] for x in d["lines"])
    failed = [k for k in d["checks"] if not k["ok"]]
    if failed and failed[0]["key"] == "identity":
        return end("refer", f"{FAILED['identity']}. {failed[0]['detail']}", failed[0]["clause"])
    if prior and "part" not in d["missing"]:
        wanted = {x["part"] for x in d["lines"] if x["status"] == "approved"}
        if wanted <= set(prior[0]["parts"]):
            return end("duplicate", f"Repair order {r['repair_order']} is already authorized") | {
                "existing": prior[0]["number"], "total": prior[0]["total"]}
        return end("refer", f"Repair order {r['repair_order']} has an authorization, and this call asks for more")
    for want in ("deny", None, "refer"):
        if want is None:
            if d["missing"]:
                return end("ask", "The worker does not guess what it did not hear.")
            continue
        for k in failed:
            if k["otherwise"] == want:
                return end(want, f"{FAILED[k['key']]}. {k['detail']}", k["clause"])

    parts = [x["part"] for x in r["lines"]]
    if len(set(parts)) < len(parts):
        return end("refer", "The same part was named on two lines")
    if any(x.get("inferred") for x in r["lines"]):
        return end("refer", "The shop never named the part; the model worked it out from the description")
    d["subtotal"] = sum(x["paid"] for x in d["lines"])
    if not d["subtotal"]:
        first = d["lines"][0]
        return end("deny", first["why"], first["clause"])
    d["deductible"] = min(c["deductible"], d["subtotal"])
    left = max(0, c["vehicle_value"] - c["paid_to_date"])
    d["total"] = min(d["subtotal"] - d["deductible"], left)
    if not d["total"]:
        return end("deny", "Nothing is left to pay after the deductible and the liability limit", "7")
    if d["total"] > AUTHORITY:
        return end("refer", f"{money(d['total'])} is over the worker's limit of {money(AUTHORITY)}: "
                            "an inspector looks at the vehicle first", "8")
    denied = sum(x["status"] == "denied" for x in d["lines"])
    capped = " Paid up to the liability limit." if d["total"] < d["subtotal"] - d["deductible"] else ""
    return end("authorize", (f"Covered in part: {denied} of {len(d['lines'])} lines denied." if denied
                             else "Covered.") + capped)


def say(status: str, d: dict, number: str | None) -> str:
    """The words for the shop. A number is spoken only after the administrator's system has confirmed it."""
    if status == "authorized":
        paid = ", ".join(x["name"].lower() for x in d["lines"] if x["status"] == "approved")
        denied = "".join(f" Not covered: {x['name'].lower()}, clause {x['clause']}." for x in d["lines"]
                         if x["status"] == "denied")
        return (f"You are authorized for {money(d['total'])}: {paid}. The number is {number}. The customer pays the "
                f"{money(d['deductible'])} deductible.{denied}")
    if status == "unknown":
        return "Please stay on the line. Do not start the repair yet: I am confirming the authorization."
    if status == "duplicate":
        return f"This repair order is already authorized under {number} for {money(d['total'])}. Please use that number."
    if status == "denied":
        return f"I cannot authorize this repair. {d['reason']}, clause {d['clause']}. A person can review it if you ask."
    if status == "referred":
        return "An adjudicator will call you back. Please do not start the repair before that call."
    return ""
