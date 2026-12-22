from datetime import date

SLA_DAYS = {"Critical": 15, "High": 30, "Medium": 90, "Low": 180}
RANK = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}


class Refused(ValueError):
    pass


def overdue_days(f: dict, today: date) -> int:
    if f["status"] in ("Closed", "Exception"):
        return 0
    return max(0, (today - date.fromisoformat(f["due"])).days)


def assign(f: dict, owner: str) -> None:
    if f["status"] == "Closed":
        raise Refused("This finding is closed.")
    if not owner.strip():
        raise Refused("Name an owner.")
    f["owner"] = owner.strip()
    if f["status"] == "Open":
        f["status"] = "Assigned"


def mark_fixed(f: dict, by: str) -> None:
    if f["status"] != "Assigned":
        raise Refused("Only an assigned finding can be marked fixed.")
    f["status"], f["fixed_by"] = "Ready to validate", by.strip() or f["owner"]


def validate(f: dict, checker: str, evidence: str) -> None:
    if f["status"] != "Ready to validate":
        raise Refused("The fix has to be reported before it can be validated.")
    if len(evidence.strip()) < 15:
        raise Refused("Write what the retest showed. A finding does not close on a say-so.")
    if not checker.strip() or checker.strip() == f["fixed_by"]:
        raise Refused("The person who made the fix cannot be the one who validates it.")
    f["status"], f["evidence"] = "Closed", f"{evidence.strip()} (checked by {checker.strip()})"


def accept_risk(f: dict, approver: str, until: str, reason: str, today: date) -> None:
    if f["status"] == "Closed":
        raise Refused("This finding is closed.")
    if not approver.strip() or not reason.strip():
        raise Refused("An exception needs the institution's approver and a reason.")
    try:
        end = date.fromisoformat(until)
    except ValueError:
        raise Refused("Give the exception an end date.") from None
    if not 0 < (end - today).days <= 365:
        raise Refused("An exception must end within the next 12 months.")
    f["status"] = "Exception"
    f["exception"] = {"approver": approver.strip(), "until": until, "reason": reason.strip()}


def escalations(state: dict, today: date) -> list[dict]:
    names = {i["id"]: i["name"] for i in state["institutions"]}
    out = []
    for f in state["findings"]:
        if f["status"] in ("Closed", "Exception"):
            continue
        late = overdue_days(f, today)
        why = []
        if late:
            why.append(f"{late} days past due")
        if not f["owner"] and f["severity"] in ("Critical", "High"):
            why.append("no owner")
        if why:
            out.append({"institution": f["institution"], "ref": f["id"], "rank": RANK[f["severity"]],
                        "text": f"{names[f['institution']]}: {f['severity']} finding {f['id']}, {', '.join(why)}"})
    for i in state["incidents"]:
        if date.fromisoformat(i["update_due"]) < today:
            out.append({"institution": i["institution"], "ref": i["id"], "rank": 0,
                        "text": f"{names[i['institution']]}: incident {i['id']} update to stakeholders is overdue"})
    return sorted(out, key=lambda e: (e["rank"], e["ref"]))


def booked(state: dict, person: str) -> int:
    """A CISO carries half of each client's planned hours; analysts share the other half."""
    mine = sum(i["planned"] for i in state["institutions"] if i["ciso"] == person) // 2
    analysts = [p["name"] for p in state["team"] if p["role"] != "CISO"]
    if person in analysts:
        mine = sum(i["planned"] for i in state["institutions"]) // 2 // len(analysts)
    return mine + sum(r["hours"] for r in state["requests"] if r["person"] == person)


def check_request(state: dict, institution: str, service: str, hours: int) -> dict:
    inst = next(i for i in state["institutions"] if i["id"] == institution)
    used = inst["planned"] + sum(r["hours"] for r in state["requests"] if r["institution"] == institution)
    left = inst["hours"] - used
    free = sorted(((p["hours"] - booked(state, p["name"]), p["name"]) for p in state["team"]), reverse=True)
    spare, person = free[0]
    gaps = []
    if service not in inst["services"]:
        gaps.append(f"Scope gap: {service} is not in the {inst['name']} contract.")
    if hours > left:
        gaps.append(f"Funding gap: {hours} hours asked, {max(left, 0)} contracted hours left this month.")
    if hours > spare:
        gaps.append(f"Capacity gap: the most open person, {person}, has {max(spare, 0)} hours.")
    return {"ok": not gaps, "gaps": gaps, "person": person,
            "next": f"Can be committed. {person} has {spare} open hours." if not gaps else
                    "Do not commit yet. Take this to the client and leadership as a change in scope or staffing."}
