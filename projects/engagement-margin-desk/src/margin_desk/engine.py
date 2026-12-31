"""Rules only: forecast, billing, findings and the steering report, from the engagement and the actions taken."""

from copy import deepcopy
from datetime import date

from .data import ENGAGEMENTS, TODAY

KINDS = {"fixed": "Fixed fee", "milestone": "Milestone billing", "tm": "Time and materials, not to exceed"}
# Delegated approval limits for a change order, by value.
AUTHORITY = [(10000, "Engagement manager"), (50000, "Practice director"), (float("inf"), "Vice president, services")]


class Refused(ValueError):
    pass


def approver(value):
    return next(who for limit, who in AUTHORITY if value <= limit)


def usd(n):
    return f"-${-n:,.0f}" if n < 0 else f"${n:,.0f}"


def _find(rows, id, field):
    for row in rows:
        if row["id"] == id:
            return row
    raise Refused(f"{field}: there is no {id} in this engagement")


def _apply(e, a):
    do, item = a["do"], a.get("item", "")
    if do == "add":
        what = a.get("what", "").strip()
        if not what:
            raise Refused("what: describe the request")
        if not a.get("hours"):
            raise Refused("hours: enter 1 to 2000 hours")
        e["extra"].append({"id": f"X{len(e['extra']) + 1}", "what": what, "hours": a["hours"]})
    elif do == "timecards":
        e["late_timecards"] = 0
    elif do in ("notice", "order", "approve", "decline"):
        x = _find(e["extra"], item, "item")
        if x.get("state") in ("approved", "declined"):
            raise Refused(f"item: {item} is already {x['state']}")
        if do == "notice":
            x["notice"] = TODAY
        elif do == "order":
            x["state"] = "waiting"
        elif x.get("state") != "waiting":
            raise Refused(f"item: {item} has no change order to {do}")
        else:
            x["state"] = "approved" if do == "approve" else "declined"
    elif do in ("criteria", "signoff"):
        m = _find(e["milestones"], item, "item")
        if do == "criteria":
            m["accept"] = a.get("what", "").strip()
            if not m["accept"]:
                raise Refused("what: write how the client will accept it")
        elif not m["accept"]:
            raise Refused(f"item: {item} has no acceptance criteria, so the client cannot sign it off")
        elif m["forecast"] > TODAY:
            raise Refused(f"item: {item} is not forecast to finish until {m['forecast']}")
        else:
            m["signed"] = True


def review(key, actions=()):
    e = deepcopy(ENGAGEMENTS[key])
    for a in actions:
        _apply(e, a)
    for x in e["extra"]:
        x["value"] = x["hours"] * e["rate"]
        x["approver"] = approver(x["value"])
        x["state"] = x.get("state", "none")
    approved = [x for x in e["extra"] if x["state"] == "approved"]
    open_ = [x for x in e["extra"] if x["state"] in ("none", "waiting")]
    hours = e["spent"] + e["to_go"] + sum(x["hours"] for x in approved + open_)
    cost = hours * e["cost"]
    orders = sum(x["value"] for x in approved)
    if e["kind"] == "tm":
        cap = e["price"] + orders
        revenue = min((hours - sum(x["hours"] for x in open_)) * e["rate"], cap)
    else:
        revenue = e["price"] + orders
    margin = round(100 * (revenue - cost) / revenue, 1)
    exposure = round(sum(r["chance"] * r["money"] / 100 for r in e["risks"]))

    findings = []

    def find(level, what, do):
        findings.append({"level": level, "what": what, "do": do})

    if margin < e["target"] - 5:
        find("red", f"Forecast margin {margin}% is more than five points under the {e['target']}% target.",
             "Take a recovery plan to the steering committee: change orders, staffing mix, remaining scope.")
    elif margin < e["target"]:
        find("amber", f"Forecast margin {margin}% is under the {e['target']}% target.", "Agree the recovery step with the practice lead.")
    for x in open_:
        if x["state"] == "none":
            find("red", f"{x['id']} is out of scope with no change order: {x['hours']} hours, {usd(x['value'])}.",
                 "Raise the change order before more work is done.")
        else:
            find("amber", f"{x['id']} change order waits for {x['approver']}.", "Get the decision, or stop the work.")
        if not x.get("notice"):
            find("amber", f"{x['id']} has no written event notice to the client.", "Send the notice today.")
    slip = 0
    billable = billed = 0
    for m in e["milestones"]:
        days = (date.fromisoformat(m["forecast"]) - date.fromisoformat(m["due"])).days
        slip = max(slip, days)
        ready = m["forecast"] <= TODAY
        m["status"] = "signed off" if m["signed"] else "ready for sign-off" if ready and m["accept"] else "open"
        m["slip"] = days
        if m["signed"]:
            billed += m["amount"]
        elif ready:
            billable += m["amount"]
            find("amber", f"{m['id']} {m['name']} is finished but not signed off" + (f": {usd(m['amount'])} cannot be billed." if m["amount"] else "."),
                 "Send the acceptance criteria and evidence to the client sponsor.")
        if not m["accept"]:
            find("amber", f"{m['id']} {m['name']} has no acceptance criteria.", "Define them with the client now, not at delivery.")
        if days > 0 and not m["signed"]:
            find("red" if days > 21 else "amber", f"{m['id']} is forecast {days} days late.", "State the cause, the new date and what depends on it.")
    if e["late_timecards"]:
        find("amber", f"{e['late_timecards']} timecards are not submitted, so actual hours are understated.", "Collect them before the forecast is reported.")
    for r in e["risks"]:
        if not r["owner"]:
            find("amber", f"Risk without an owner: {r['what']}.", "Name one.")

    over = (e["spent"] + e["to_go"]) * e["rate"] - (e["price"] + orders)
    if e["kind"] == "tm" and over > 0:
        find("red", f"The work forecast is {usd(over)} over the not-to-exceed amount and cannot be billed.",
             "Agree a new ceiling or cut scope before the current one is reached.")

    levels = {f["level"] for f in findings}
    health = "red" if "red" in levels else "amber" if levels else "green"
    numbers = {"revenue": revenue, "cost": cost, "margin": margin, "target": e["target"], "hours": hours,
               "billed": billed, "billable": billable, "exposure": exposure, "slip": slip}
    return {**e, "key": key, "kind_name": KINDS[e["kind"]], "today": TODAY, "numbers": numbers, "findings": findings,
            "health": health, "report": report(e, numbers, findings, health), "schedule": schedule(e)}


def report(e, n, findings, health):
    order = sorted(findings, key=lambda f: f["level"] != "red")
    decisions = [f"Approve or decline {x['id']} ({usd(x['value'])}): {x['what']}. Authority: {x['approver']}."
                 for x in e["extra"] if x["state"] in ("none", "waiting")]
    lines = [
        f"STEERING COMMITTEE REPORT, {TODAY}", f"{e['name']} ({KINDS[e['kind']]})", "",
        f"Overall: {health.upper()}",
        f"Forecast revenue {usd(n['revenue'])}, cost {usd(n['cost'])}, margin {n['margin']}% (target {n['target']}%).",
        f"Billed {usd(n['billed'])}. Finished and waiting for sign-off: {usd(n['billable'])}.",
        f"Weighted risk exposure {usd(n['exposure'])}.", "", "Milestones",
        *[f"- {m['id']} {m['name']}: {m['status']}, forecast {m['forecast']}" for m in e["milestones"]],
        "", "Issues and recovery actions", *([f"- {f['what']} Action: {f['do']}" for f in order] or ["- None."]),
        "", "Decisions needed", *([f"- {d}" for d in decisions] or ["- None."]),
    ]
    return "\n".join(lines)


def schedule(e):
    """CSV that Microsoft Project's import wizard reads: one task per milestone."""
    rows = ["Name,Baseline Finish,Finish,Cost,Notes"]
    for m in e["milestones"]:
        cells = [f"{m['id']} {m['name']}", m["due"], m["forecast"], str(m["amount"]), m["accept"]]
        rows.append(",".join('"' + ("'" + c if c[:1] in "=+-@" else c).replace('"', '""') + '"' for c in cells))
    return "\r\n".join(rows) + "\r\n"
