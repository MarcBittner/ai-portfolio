"""Makes next year's plan: the money, the work that would lose its place, and the steps.

A first draft puts each step straight after the one before. The second part (checker.py) reads it.
What it refuses is repaired here: the step waits for the busy weeks to pass, or the old contract
runs one more year and the money shows it.
"""

from datetime import date, timedelta

from . import checker, finder

CHOICES = ("fundraising", "admissions", "both")
TODAY = date(2027, 1, 11)
YEAR_START = date(2027, 7, 1)
PRESIDENT_ABOVE = 25000
BUSY = [(date(y, a, b), date(y, c, d)) for y in (2027, 2028, 2029, 2030)
        for a, b, c, d in ((11, 20, 12, 31), (6, 15, 7, 15))]
BUSY += [(term - timedelta(14), term - timedelta(1)) for term in
         (date(2027, 1, 19), date(2027, 8, 30), date(2028, 1, 18), date(2028, 8, 28))]


def long_date(day):
    return f"{day:%B} {day.day}, {day.year}"


def add_years(day, years):
    return day.replace(year=day.year + years, day=min(day.day, 28) if day.month == 2 else day.day)


def decider(price):
    return "president's group" if price > PRESIDENT_ABOVE else "finance chief"


def clear_start(start, length):
    """The first day from start on which `length` days in a row fall in no busy week."""
    moved = True
    while moved:
        moved = False
        for first, last in BUSY:
            if start <= last and start + timedelta(length - 1) >= first:
                start, moved = last + timedelta(1), True
    return start


def clear_day_before(day):
    for first, last in sorted(BUSY, reverse=True):
        if first <= day <= last:
            day = first - timedelta(1)
    return day


def join(words):
    words = list(words)
    return " and ".join(filter(None, [", ".join(words[:-1]), words[-1]])) if words else ""


def support_of(records):
    table = records["providers"]
    rows = table[table["runs_file"] != ""]
    last_year = rows[(rows["month"] >= "2026-01") & (rows["month"] <= "2026-12")]
    first = rows.iloc[0]
    last = date.fromisoformat(first["last_day_to_say_no"])
    while last < TODAY:
        last = add_years(last, 1)
    return {"name": first["provider"], "price": int(first["yearly_price"]), "last_day": last,
            "file": first["runs_file"],
            "missed": int((last_year["kept_answer_hours"] > last_year["promised_answer_hours"]).sum()),
            "months": len(last_year)}


def step(kind, what, start, by, who, decides):
    return {"kind": kind, "what": what, "start": start, "by": by, "who": who, "decides": decides}


def provider_step(support):
    return step("provider", f"Decide on the {support['name'].lower()}'s own contract: it missed its promised answer "
                f"time in {support['missed']} of the last {support['months']} months", TODAY, support["last_day"],
                "finance chief", decider(support["price"]))


def move_steps(keep, old, losing, support, repair):
    heads = join(sorted({p["confirm"] for p in losing})) or "finance chief"
    kept, gone = keep["program"], old["program"]
    seasonal = [p for p in losing if len(p["months"]) <= 2]
    end = date.fromisoformat(old["contract_end"])
    last = date.fromisoformat(old["last_day_to_say_no"])
    added = 0
    while True:
        steps = [step("confirm", f"Each department confirms that its work has a new place in the {kept}",
                      TODAY, TODAY + timedelta(27), heads, "each head for their own department")]

        def after(length, moving=True, steps=steps):
            start = steps[-1]["by"] + timedelta(1)
            if moving and repair:
                start = clear_start(start, length)
            return start, start + timedelta(length - 1)

        start, by = after(14, moving=False)
        latest = add_years(last, added)
        if repair and start <= latest < by:
            by = latest
        steps.append(step("say_no", f"Tell the maker of the {gone} that the contract will not be renewed",
                          start, by, "finance chief", decider(int(old["yearly_price"]))))
        owner = f"head of {old['contacts_for']}"
        start, by = after(14)
        steps.append(step("copy", f"Copy the contacts out of the {gone}, read them back into the {kept} "
                          "and count them", start, by, support["name"].lower(), owner))
        start, by = after(21)
        steps.append(step("setup", f"Set up the work in the {kept} and rebuild the files it sends",
                          start, by, support["name"].lower(), heads))
        if seasonal:
            start, by = after(21)
            steps.append(step("try", "Try each seasonal piece in the new place with last year's data: "
                              + join(p["work"] for p in seasonal), start, by, heads, heads))
        off = add_years(end, added)
        if repair:
            off = clear_day_before(off)
        steps.append(step("off", f"Turn off the {gone} and stop the nightly file to it", off, off,
                          support["name"].lower(), "finance chief"))
        said, done = steps[1]["by"], steps[-2]["by"]
        if not repair or (said <= add_years(last, added) and done < off):
            return steps, added
        added += 1


def make(records, choice, found=None):
    if choice not in CHOICES:
        raise ValueError("no such choice")
    found = found or finder.find(records)
    programs = records["programs"]
    providers = records["providers"].drop_duplicates("provider")
    support = support_of(records)
    pair = {r["contacts_for"]: r for r in programs.to_dict("records") if r["contacts_for"]}
    old = None if choice == "both" else pair["admissions" if choice == "fundraising" else "fundraising"]
    keep = None if choice == "both" else pair[choice]
    losing = [] if old is None else sorted((w for w in found["work"] if w["program"] == old["program"]),
                                           key=lambda w: (w["months"][0] if len(w["months"]) < 12 else 0, w["work"]))

    plan = {"choice": choice, "losing": losing, "years_added": 0, "added_places": 0, "year_after": 0,
            "refused": [], "support": support,
            "keep": keep["program"] if keep else None, "old": old["program"] if old else None}
    if old is None:
        first = min(date.fromisoformat(p["last_day_to_say_no"]) for p in pair.values())
        while first < TODAY:
            first = add_years(first, 1)
        heads = join(sorted({finder.role(w["department"]) for w in found["work"]
                             if w["program"] in {p["program"] for p in pair.values()}}))
        plan["steps"] = [
            step("confirm", "Each department confirms its list of work in the two contact programs", TODAY,
                 TODAY + timedelta(27), heads, "each head for their own department"),
            provider_step(support),
            step("renew", "Let both contact programs renew, and name one owner for each", min(TODAY + timedelta(28), first), first,
                 "finance chief", decider(max(int(p["yearly_price"]) for p in pair.values()))),
        ]
        plan["refused"] = checker.refusals(records, plan)
    else:
        for repair in (False, True):
            steps, added = move_steps(keep, old, losing, support, repair)
            plan["steps"] = steps[:1] + [provider_step(support)] + steps[1:]
            plan["years_added"] = added
            if repair:
                break
            refused = checker.refusals(records, plan)
            if not refused:
                break
            plan["refused"] = refused
    plan["extra_year"] = plan["years_added"] > 0
    plan["steps"].sort(key=lambda s: (s["by"], s["kind"] != "provider"))

    def line(label, budget, amount, note=""):
        return {"label": label, "budget": budget, "plan": amount, "note": note}

    money = []
    for row in programs.to_dict("records") + providers.to_dict("records"):
        label = row.get("program") or row["provider"]
        price = int(row["yearly_price"])
        if old is not None and label == old["program"]:
            end = add_years(date.fromisoformat(old["contract_end"]), plan["years_added"])
            months = sum(1 for m in range(12) if date(2027 + (6 + m) // 12, (6 + m) % 12 + 1, 1) <= end)
            money.append(line(label, price, round(price * months / 12),
                              f"contract ends {long_date(end)}: {months} of 12 months paid"))
        else:
            money.append(line(label, price, price))
    if old is not None:
        places = len(set(found["people"].get(old["program"], [])) - set(found["people"].get(keep["program"], [])))
        copied = next(s for s in plan["steps"] if s["kind"] == "copy")["start"].replace(day=1)
        months = min(12, max(0, (2028 - copied.year) * 12 + 7 - copied.month))
        each = int(keep["price_per_extra_person"])
        plan["added_places"] = places
        plan["year_after"] = int(old["yearly_price"]) - places * each
        money.append(line(f"{places} more paid places in the {keep['program']}", 0,
                          round(places * each * months / 12), f"${each:,} a person a year, {months} months"))
        money.append(line("Moving the contacts and the work, once", 0, int(keep["cost_to_move_in"]),
                          "the whole cost, also any part paid before July"))
    plan["money"] = money
    plan["total_budget"] = sum(m["budget"] for m in money)
    plan["total_plan"] = sum(m["plan"] for m in money)
    plan["questions"] = [q for q in found["questions"]]
    plan["ended"] = found["ended"]
    return plan
