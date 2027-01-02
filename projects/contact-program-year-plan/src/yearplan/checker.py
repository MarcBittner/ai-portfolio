"""The second part: adds the money again and checks each step.

Written from docs/rules.md. It takes nothing from the part that makes the plan except the plan.
"""

from datetime import date, timedelta

TERMS = (date(2027, 1, 19), date(2027, 8, 30), date(2028, 1, 18), date(2028, 8, 28))
NEXT_YEAR = [date(2027, m, 1) for m in range(7, 13)] + [date(2028, m, 1) for m in range(1, 7)]
MOVES = ("copy", "setup", "try", "off")
PAIR = {"fundraising": "admissions", "admissions": "fundraising"}


def busy(day):
    if any(term - timedelta(days=14) <= day < term for term in TERMS):
        return True
    if (day.month == 11 and day.day >= 20) or day.month == 12:
        return True
    return (day.month == 6 and day.day >= 15) or (day.month == 7 and day.day <= 15)


def later(day, years):
    if day.month == 2 and day.day == 29:
        day = day.replace(day=28)
    return day.replace(year=day.year + years)


def contact_program(records, kind):
    table = records["programs"]
    return table[table["contacts_for"] == kind].iloc[0]


def step_of(plan, kind):
    return next((s for s in plan["steps"] if s["kind"] == kind), None)


def years_added(plan, old):
    """How many more years the old contract runs, judged by the day the college says no."""
    said = step_of(plan, "say_no")["by"]
    off = step_of(plan, "off")["by"]
    end, last = date.fromisoformat(old["contract_end"]), date.fromisoformat(old["last_day_to_say_no"])
    added = 0
    while said > later(last, added) or off > later(end, added):
        added += 1
    return added


def money_total(records, plan):
    programs = records["programs"]
    providers = records["providers"].drop_duplicates("provider")
    total = int(sum(programs["yearly_price"]) + sum(providers["yearly_price"]))
    if plan["choice"] == "both":
        return total
    keep = contact_program(records, plan["choice"])
    old = contact_program(records, PAIR[plan["choice"]])

    end = later(date.fromisoformat(old["contract_end"]), plan["years_added"])
    running = len([first for first in NEXT_YEAR if first <= end])
    total -= int(old["yearly_price"]) - round(int(old["yearly_price"]) * running / 12)

    use = records["signins"]
    opened = use[(use["part_used"] != "") & (use["part_used"] != "password change")]
    extra = set(opened[opened["program"] == old["program"]]["account"]) - set(
        opened[opened["program"] == keep["program"]]["account"])
    copied = step_of(plan, "copy")["start"].replace(day=1)
    paid_months = len([first for first in NEXT_YEAR if first >= copied])
    total += round(len(extra) * int(keep["price_per_extra_person"]) * paid_months / 12)
    return total + int(keep["cost_to_move_in"])


def refusals(records, plan):
    found = []
    steps = plan["steps"]
    if len(steps) > 8:
        found.append("more than eight steps")
    if [s["kind"] for s in steps].count("provider") != 1:
        found.append("no single step for the support provider")
    else:
        table = records["providers"]
        support = table[table["runs_file"] != ""].iloc[0]
        last = date.fromisoformat(support["last_day_to_say_no"])
        while last < date(2027, 1, 11):
            last = later(last, 1)
        if step_of(plan, "provider")["by"] > last:
            found.append("the provider step is after its last day to say no")
    if any(a > b for a, b in ((s["start"], s["by"]) for s in steps)):
        found.append("a step ends before it starts")
    if plan["choice"] == "both":
        return found

    old = contact_program(records, PAIR[plan["choice"]])
    end, last = date.fromisoformat(old["contract_end"]), date.fromisoformat(old["last_day_to_say_no"])
    if last >= end:
        found.append("the last day to say no is not before the contract ends")
    say_no, copy, off = step_of(plan, "say_no"), step_of(plan, "copy"), step_of(plan, "off")
    if not (say_no and copy and off):
        return found + ["a step is missing"]
    if say_no["by"] > later(last, plan["years_added"]):
        found.append("say no: after the last day to say no")
    if off["by"] > later(end, plan["years_added"]):
        found.append("off: after the contract ends")
    if years_added(plan, old) > plan["years_added"]:
        found.append("the money counts fewer years than the steps need")
    confirm = step_of(plan, "confirm")
    if not confirm or confirm["by"] > say_no["start"]:
        found.append("departments have not confirmed before the college says no")
    for step in steps:
        if step["kind"] not in MOVES:
            continue
        day = step["start"]
        while day <= step["by"]:
            if busy(day):
                found.append(f"{step['kind']}: work is moved in a busy week")
                break
            day += timedelta(days=1)
    if copy["by"] >= off["start"]:
        found.append("copy: the contacts are not counted before the old program goes off")
    seasonal = [p for p in plan["losing"] if len(p["months"]) <= 2]
    if seasonal:
        trial = step_of(plan, "try")
        if not trial:
            return found + ["try: a seasonal piece is never tried"]
        if trial["by"] >= off["start"]:
            found.append("try: after the old program goes off")
        for piece in seasonal:
            turn = min(date(year, month, 1) for year in range(off["by"].year, off["by"].year + 3)
                       for month in piece["months"] if date(year, month, 1) > off["by"])
            if trial["by"] >= turn:
                found.append(f"try: {piece['work']} is not tried before its next turn")
    return found
