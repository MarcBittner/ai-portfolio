"""Writes the 40 made-up requests and their answers. Nothing that checks a request may import this file."""

import random
from datetime import date, timedelta

from . import layouts as L

SEED = 20260710
FAULTS = ("paid_other_house", "sent_twice", "other_address", "not_seen", "over_budget", "moved_no_yes",
          "waiver_short", "bills_short")
ODD = ("weekly_container", "split_bill", "second_part", "same_plan", "signed_move", "earlier_request")
LAYOUTS = ("table", "letter", "fields", "receipt")

TRADES = {
    "framing": ["Northbeam Framing", "Tallpost Carpentry", "Cedarline Frame Co."],
    "roof": ["Slatecap Roofing", "Highridge Roof Works"],
    "plumbing": ["Bluepipe Plumbing Co.", "Copperbend Plumbing"],
    "wiring": ["Brightline Electric", "Fusewell Electrical"],
    "windows": ["Clearpane Window Supply", "Sashworks Glazing"],
    "site": ["Rollaway Containers", "Fenceline Site Services"],
}
WORK = {
    "framing": ["Floor joists and subfloor", "Wall framing, ground floor", "Wall framing, upper floor",
                "Roof trusses set and braced", "Stair stringers", "Sheathing nailed off"],
    "roof": ["Underlayment and flashing", "Shingles, main roof", "Gutters and downpipes", "Ridge vent",
             "Porch roof"],
    "plumbing": ["Rough-in drain pipe", "Water supply lines", "Vent stacks", "Gas line", "Set fixtures",
                 "Pressure test"],
    "wiring": ["Rough wiring", "Service panel", "Outlets and switches", "Light fittings", "Smoke alarms"],
    "windows": ["Windows delivered", "Windows set and sealed", "Patio door", "Window trim"],
    "site": ["Debris container, one week", "Portable toilet, one week", "Temporary fence rental"],
}
STREETS = ["Alder Row", "Quarry Lane", "Fern Court", "Mill Terrace", "Orchard Way", "Kestrel Drive", "Larch Close",
           "Pebble Street"]
PHRASES = {
    "done": ["The {x} work is complete.", "Saw the {x} work in place and finished.", "{X}: done, checked on site.",
             "All of the {x} work billed is installed."],
    "not_done": ["No {x} work seen.", "The {x} work has not been started.",
                 "Could not see any {x} work; the materials are still stacked in the yard."],
}


def _amounts(rng, n, low=900, high=7000):
    return [rng.randrange(low, high, 50) * 100 for _ in range(n)]


def _bill_facts(rng, line, place, last):
    works = rng.sample(WORK[line], min(len(WORK[line]), rng.randint(1, 3)))
    end = last - timedelta(days=rng.randint(0, 6))
    return {"trade": rng.choice(TRADES[line]), "number": f"{line[:2].upper()}-{rng.randint(100, 9999)}",
            "place": place, "from": end - timedelta(days=rng.randint(1, 12)), "to": end,
            "lines": list(zip(works, _amounts(rng, len(works))))}


def _paid(facts, house, line, on, used=None):
    return {"house": house, "line": line, "on": on, "facts": facts,
            "used": sum(c for _, c in facts["lines"]) if used is None else used}


def case(index: int, kind: str | None, variant: int) -> dict:
    """One request. `kind` is a planted fault, an odd but right situation, or None."""
    rng = random.Random(f"{SEED}-{index}")
    numbers = rng.sample(range(2, 99), 2)
    here, other = (f"{n} {STREETS[(index + i) % len(STREETS)]}" for i, n in enumerate(numbers))
    day = date(2026, 3, 2) + timedelta(days=index * 5)
    visit = day - timedelta(days=2)
    lines = rng.sample(["framing", "roof", "plumbing", "wiring", "windows"], 2)
    if kind == "weekly_container":
        lines[1] = "site"
    bills = {ln: _bill_facts(rng, ln, here, visit - timedelta(days=2)) for ln in lines}
    total = {ln: sum(c for _, c in b["lines"]) for ln, b in bills.items()}
    asked = dict(total)
    budget = {ln: total.get(ln, 0) * 3 + 10_000_00 for ln in L.LINE_NAMES}
    paid_before = {ln: total.get(ln, 0) // 2 for ln in L.LINE_NAMES}
    paid, moved, signed = [], [], []
    seen = {ln: "done" for ln in lines}
    bad = rng.choice(lines)
    b = bills[bad]
    waiver_line = bad if kind in (None, "waiver_short") or kind in ODD else lines[0]
    waiver_amount_off, waiver_days_off = 0, 0
    earlier = day - timedelta(days=28)
    billed_numbers = {ln: [bills[ln]["number"]] for ln in lines}

    if kind == "paid_other_house":
        old = {**b, "place": other, "number": b["number"] if variant == 0 else b["number"] + "-A"}
        paid.append(_paid(old, "other", bad, earlier))
    elif kind == "sent_twice":
        paid.append(_paid({**b, "number": f"{bad[:2].upper()}-{rng.randint(10000, 99999)}"}, "this", bad, earlier))
    elif kind == "other_address":
        b["place"] = other
    elif kind == "not_seen":
        if variant == 0:
            seen[bad] = "not_done"
        else:
            # This one bill says its work ended after the inspector had left.
            b["to"] = visit + timedelta(days=1)
    elif kind == "over_budget":
        paid_before[bad] = budget[bad] - asked[bad] + rng.randrange(100, 900, 50) * 100
    elif kind == "moved_no_yes":
        source = next(ln for ln in L.LINE_NAMES if ln not in lines)
        short = rng.randrange(500, 800, 50) * 100
        paid_before[bad] = budget[bad] - asked[bad] + short
        moved.append((source, bad, short))
    elif kind == "waiver_short":
        if variant == 0:
            waiver_amount_off = rng.randrange(100, 900, 50) * 100
        else:
            waiver_days_off = rng.randint(1, 4)
    elif kind == "bills_short":
        asked[bad] += rng.randrange(200, 1500, 50) * 100
    elif kind == "weekly_container":
        price = rng.randrange(350, 700, 25) * 100
        b = bills["site"] = {**bills["site"], "trade": "Rollaway Containers",
                             "lines": [("Debris container, one week", price)],
                             "to": visit - timedelta(days=2), "from": visit - timedelta(days=9)}
        total["site"] = asked["site"] = price
        billed_numbers["site"] = [b["number"]]
        for week in (1, 2):
            old = {**b, "number": f"SI-{rng.randint(100, 9999)}", "from": b["from"] - timedelta(days=7 * week),
                   "to": b["to"] - timedelta(days=7 * week)}
            paid.append(_paid(old, "this", "site", old["to"] + timedelta(days=3)))
    elif kind == "split_bill":
        # One bill covers both budget lines; each request line takes its own share of it.
        first, second = lines
        whole = {**bills[first], "lines": bills[first]["lines"] + bills[second]["lines"],
                 "to": min(bills[first]["to"], bills[second]["to"])}
        whole["from"] = whole["to"] - timedelta(days=9)
        bills = {first: whole}
        billed_numbers = {first: [whole["number"]], second: [whole["number"]]}
        waiver_line = first
    elif kind == "second_part":
        old = {**b, "number": b["number"] + "-1", "from": b["from"] - timedelta(days=30),
               "to": b["to"] - timedelta(days=30)}
        paid.append(_paid(old, "this", bad, earlier))
        b["billed_before"] = total[bad]
        b["number"] += "-2"
        billed_numbers[bad] = [b["number"]]
        budget[bad] += total[bad]
        paid_before[bad] += total[bad]
    elif kind == "same_plan":
        b = bills[bad] = {**b, "trade": "Clearpane Window Supply",
                          "lines": [("18 windows delivered and set", total[bad])]}
        old = {**b, "place": other, "number": f"WI-{rng.randint(100, 9999)}",
               "from": b["from"] - timedelta(days=14), "to": b["to"] - timedelta(days=14)}
        paid.append(_paid(old, "other", bad, earlier))
    elif kind == "signed_move":
        source = next(ln for ln in L.LINE_NAMES if ln not in lines)
        short = rng.randrange(500, 800, 50) * 100
        paid_before[bad] = budget[bad] - asked[bad] + short
        moved.append((source, bad, short))
        signed.append((source, bad, short))
    elif kind == "earlier_request":
        share = total[bad] // 2
        asked[bad] = total[bad] - share
        paid.append(_paid(dict(b), "this", bad, earlier, used=share))

    scanned = index % 4 == 1
    papers = []
    request = {"number": rng.randint(2, 7), "builder": f"Builder {index:02d} Homes", "place": here, "date": day,
               "moved": moved, "lines": [(ln, asked[ln], billed_numbers[ln]) for ln in lines]}
    papers.append(L.paper("request", "request", "The builder's request", L.request(request)))
    for i, (ln, facts) in enumerate(bills.items()):
        facts = {**facts, "scanned": scanned}
        layout = LAYOUTS[(index + i) % len(LAYOUTS)]
        papers.append(L.paper(f"bill-{ln}", "bill", f"{facts['trade']}, bill {facts['number']}",
                              L.bill(facts, layout)))
    note_items = [
        (ln, seen[ln], rng.choice(PHRASES[seen[ln]]).format(x=L.LINE_NAMES[ln].lower(), X=L.LINE_NAMES[ln]))
        for ln in lines
    ]
    papers.append(L.paper("inspection", "inspection", "The inspector's note",
                          L.inspection({"place": here, "date": visit, "items": note_items})))
    w = bills.get(waiver_line) or next(iter(bills.values()))
    papers.append(L.paper("waiver", "waiver", "Lien waiver", L.waiver({
        "trade": w["trade"], "place": here, "amount": sum(c for _, c in w["lines"]) - waiver_amount_off,
        "through": w["to"] - timedelta(days=waiver_days_off)})))

    at_fault = None
    if kind in FAULTS:
        at_fault = waiver_line if kind == "waiver_short" else bad
    return {
        "id": f"R{index:02d}", "builder": request["builder"], "date": day, "here": here, "other": other, "budget": budget,
        "paid_before": paid_before, "signed": signed, "paid": paid, "papers": papers,
        "answer": {"fault": kind if kind in FAULTS else None, "line": at_fault,
                   "odd": kind if kind in ODD else None},
    }


def cases() -> list[dict]:
    plan = [(k, v) for k in FAULTS for v in (0, 1)]
    plan += [(k, i) for k in ODD for i in range(3 if k in ODD[:4] else 2)]
    plan += [(None, i) for i in range(40 - len(plan))]
    return [case(i, kind, variant) for i, (kind, variant) in enumerate(plan, 1)]
