"""The change order the code drafts, and the rules a person's approval has to pass."""

from math import ceil

from . import analysis

REPAIRS = {
    "first": "Go back to the first washer",
    "tighten": "Keep the washer, tighten harder",
    "third": "A new washer from a third maker",
}
DRAFTER = "Engineer who drafted it"
SITE_WORK = ("Site work: power off, by a qualified person. The safety lab is asked before the first visit "
             "whether a repaired cabinet keeps its mark.")
APPROVERS = ["Head of sustaining engineering", "Quality manager", "Plant manager"]
ROLES = [*APPROVERS, DRAFTER]
NAME_LIMIT = 60


class Refused(Exception):
    pass


def allowed_parts(rec):
    return [row["Value"] for row in rec.safety if row["Subject"] == "Spring washer allowed"]


def file_value(rec, subject):
    return next(row["Value"] for row in rec.safety if row["Subject"] == subject)


def file_tightening(rec):
    return int(file_value(rec, "Tightening value, foot-pounds"))


def test_record(rec, item, tightening):
    """The bench rows for this washer at this tightening, or None when nobody ran them."""
    rows = [r for r in rec.bench if r["Item Number"] == item and int(r["Tightening ft-lb"]) == tightening]
    if not rows:
        return None
    limit = rec.rates["bench_limit_percent"]
    table = []
    for rounds in sorted({int(r["Rounds"]) for r in rows}):
        rises = [100 * (float(r["After uOhm"]) / float(r["Before uOhm"]) - 1)
                 for r in rows if int(r["Rounds"]) == rounds]
        table.append({"rounds": rounds, "joints": len(rises), "worst": round(max(rises), 1),
                      "over": sum(x > limit for x in rises)})
    final = table[-1]
    return {"item": item, "tightening": tightening, "table": table,
            "passed": final["rounds"] >= rec.rates["bench_rounds"] and final["over"] == 0}


test_record.__test__ = False


def _fates(result, repair):
    c, hits, rec = result["counts"], result["hits"], result["records"]
    at = {k: sum(1 for s, how in hits.items() if how == "may" and rec.cabinets[s]["Status"] == k)
          for k in analysis.STATUS}
    swap = repair != "tighten"
    verb = "replace the washers" if swap else "tighten again"
    shelf = int(rec.item("second")["On Hand"])
    stock = {"first": f"Block and scrap {shelf} second washers on the shelf; take them out of spare kits.",
             "third": f"Hold {shelf} second washers on the shelf; block them in spare kits.",
             "tighten": f"Use up {shelf} second washers on the shelf."}[repair]
    look = (f"Look first: {at['building']} being built, {at['ready']} ready to ship, "
            f"{at['customer']} at customers. Then as above if found.")
    return [
        ("Stock and spare kits", None, stock),
        ("Being built", c["building"], f"Rework before test: {verb}."),
        ("Ready to ship", c["ready"], f"Hold. {verb.capitalize()} before shipping."),
        ("At customers, built with it", c["customer"] + 1,
         f"On site with the power off, by a qualified person: {verb}. Includes the reported cabinet."),
        ("At customers, through spare kits", c["kit"], f"Same site work: {verb}."),
        ("May have it", c["may"], look),
    ]


def _costs(result, repair):
    rec, c = result["records"], result["counts"]
    r = rec.rates
    kind = "tighten" if repair == "tighten" else "swap"
    plant = c["building"] + c["ready"]
    field = c["customer"] + c["kit"] + 1
    may = [rec.cabinets[s]["Status"] for s, how in result["hits"].items() if how == "may"]
    may_field = may.count("customer")
    lines = []
    if repair != "tighten":
        item = rec.item(repair)
        joints = int(file_value(rec, "Bolted joints with a spring washer"))
        lines.append(("Washers", (plant + field) * joints, float(item["Unit Price USD"])))
    lines += [
        ("Plant work, per cabinet", plant, r[f"{kind}_plant_hours"] * r["plant_hour"]),
        ("Site visit and work, per cabinet", field,
         r[f"{kind}_visit"] + r[f"{kind}_field_hours"] * r["field_hour"]),
        ("First look at a customer", may_field, r["look_visit"]),
        ("First look in the plant", len(may) - may_field, r["look_plant_hours"] * r["plant_hour"]),
    ]
    if repair == "third":
        lines.append(("Safety lab evaluation", 1, r["lab_fee"]))
    return [{"what": w, "quantity": q, "each": round(e, 2), "total": round(q * e, 2)}
            for w, q, e in lines], field


def draft(result, repair):
    """None unless the records name the washer: there is nothing to order otherwise."""
    if result["verdict"] != "washer":
        return None
    rec = result["records"]
    r = rec.rates
    old = rec.item("second")
    new = old if repair == "tighten" else rec.item(repair)
    file_ft_lb = file_tightening(rec)
    tightening = int(r["harder_ft_lb"]) if repair == "tighten" else file_ft_lb
    test = test_record(rec, new["Item Number"], tightening)
    cost_lines, field = _costs(result, repair)
    now = test_record(rec, old["Item Number"], file_ft_lb)
    cause = (f"On the bench, at {file_ft_lb} foot-pounds, {now['table'][-1]['over']} of "
             f"{now['table'][-1]['joints']} joints with the second washer went over the limit after "
             f"{now['table'][-1]['rounds']} warm and cold rounds (worst rise in resistance "
             f"{now['table'][-1]['worst']} %). Higher resistance means more heat.")
    per_week = r["tighten_cabinets_per_week" if repair == "tighten" else "swap_cabinets_per_week"]
    site_weeks = ceil(field / per_week)
    wait, waiting_for = 0, ""
    if repair == "first":
        wait, waiting_for = int(new["Lead Time Weeks"]), "washer delivery"
    elif repair == "third":
        wait, waiting_for = max(int(r["lab_weeks"]), int(new["Lead Time Weeks"])), "lab evaluation"
    joints = int(file_value(rec, "Bolted joints with a spring washer"))
    effective = min(s for s, cab in rec.cabinets.items() if cab["Status"] == "building")

    if repair == "tighten":
        lines = [{"old": f"Tightening {file_ft_lb} foot-pounds", "new": f"Tightening {tightening} foot-pounds",
                  "quantity": joints, "effective_serial": effective}]
    else:
        lines = [{"old": f"{old['Item Number']} {old['Description']}",
                  "new": f"{new['Item Number']} {new['Description']}",
                  "quantity": joints, "effective_serial": effective}]

    if tightening != file_ft_lb:
        state = "refused"
        again = ("in the heat test the joint got loose again"
                 if test and not test["passed"] else "no heat test shows that it holds")
        reason = (f"The safety file of this cabinet fixes the tightening at {file_ft_lb} foot-pounds. "
                  "Another value is no longer the product the safety lab tested. "
                  f"And it does not remove the cause: {again}.")
        approval = "Approval: refused."
    elif new["Item Number"] not in allowed_parts(rec):
        state = "held"
        reason = (f"{new['Item Number']} is in no line of the safety file, and no heat test has been run "
                  "on it. This order can only ask the safety lab to evaluate it.")
        approval = "Approval: held until the safety lab has evaluated the washer."
    elif not test or not test["passed"]:
        state, reason = "held", "The heat test is missing or failed."
        approval = "Approval: held."
    else:
        state, reason = "can be approved", "The washer is in the safety file and passed the heat test."
        approval = "Approval: a person can sign."

    extra = (float(new["Unit Price USD"]) - float(old["Unit Price USD"])) * joints * r["cabinets_per_year"]
    trade = None
    if repair == "first":
        trade = (f"What it costs to go back: {new['Lead Time Weeks']} weeks delivery instead of "
                 f"{old['Lead Time Weeks']}, ${float(new['Unit Price USD']):.2f} a washer instead of "
                 f"${float(old['Unit Price USD']):.2f}, about ${extra:,.0f} more a year. "
                 "That is why the second washer was brought in.")
    elif repair == "tighten":
        trade = "Tighter tightening can be right on another product, with its own tests. This file says 55."
        trade = trade.replace("55", str(file_ft_lb))
    return {
        "repair": repair, "title": REPAIRS[repair], "state": state, "reason": reason,
        "approval_line": approval, "site_work": SITE_WORK, "trade_off": trade, "cause": cause,
        "old_part": old["Item Number"], "new_part": new["Item Number"], "tightening": tightening,
        "lines": lines, "fates": [{"where": w, "count": n, "what": t} for w, n, t in _fates(result, repair)],
        "cost_lines": cost_lines, "cost": round(sum(x["total"] for x in cost_lines)),
        "weeks": wait + site_weeks,
        "weeks_text": (f"{wait} weeks for {waiting_for}, then {site_weeks} weeks of work" if wait
                       else f"{site_weeks} weeks of work, nothing to wait for"),
        "test": test,
    }


def check(result, order, request):
    """Raises Refused. The same rules hold whatever the page did or did not offer."""
    rec = result["records"]
    name, role = request.get("name"), request.get("role")
    part, tightening = request.get("part"), request.get("tightening")
    if part not in allowed_parts(rec):
        raise Refused("That washer is not in the safety file.")
    if type(tightening) is not int or tightening != file_tightening(rec):
        raise Refused("That tightening value is not the one in the safety file.")
    if order["state"] != "can be approved":
        raise Refused(order["reason"])
    if part != order["new_part"] or tightening != order["tightening"]:
        raise Refused("The request does not match the drafted order.")
    test = order["test"]
    if not test or not test["passed"]:
        raise Refused("The heat test is missing or failed.")
    if role == DRAFTER:
        raise Refused("The person who drafted the order cannot approve it.")
    if role not in APPROVERS:
        raise Refused("Choose a role from the list.")
    if not isinstance(name, str) or not 0 < len(name.strip()) <= NAME_LIMIT or not name.isprintable():
        raise Refused(f"Write your name, up to {NAME_LIMIT} characters.")
