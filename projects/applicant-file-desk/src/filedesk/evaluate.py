"""Runs the engine over labelled made-up files. Labels come from the builder's parameters, not from the engine."""
from . import engine, samples

LAYOUTS = ("plain", "payroll", "columns", "european")
FAULTS = ("", "gross raised", "stub rewritten", "gross and deductions raised", "statement line edited", "pay never deposited", "someone else's stub", "old stubs", "all documents forged alike")
PEOPLE = (("Priya Nair", 250_000), ("Sam Okafor", 187_550), ("Luis Ortega", 312_075))


def cases():
    for i, layout in enumerate(LAYOUTS):
        for j, fault in enumerate(FAULTS):
            name, gross = PEOPLE[(i + j) % 3]
            yield fault or "honest file", layout, name, samples.wages(name, gross, layout, fault), gross
    for monthly, scale, lost in ((114_300, 100, 0), (0, 130, 0), (90_050, 80, 0), (114_300, 100, 3), (0, 100, 1)):
        yield "gig payouts missing" if lost else "honest file", "gig", "Dana Whitfield", samples.gig_file("Dana Whitfield", monthly, scale, lost), None
    yield "offer letter only", "offer", "Mei Tanaka", samples.offer("Mei Tanaka"), None


def run(off: set) -> dict:
    groups, fields, wrong = {}, {}, {"passed_but_should_not": [], "held_but_honest": [], "income_wrong_when_passed": 0}
    n = 0
    for group, layout, name, (docs, truth, should_hold), gross in cases():
        n += 1
        r = engine.check_file(name, docs, off=off)
        held = r["verdict"] == "needs a person"
        g = groups.setdefault(group, {"files": 0, "sent_to_person": 0, "should_be": 0})
        g["files"] += 1
        g["sent_to_person"] += held
        g["should_be"] += should_hold
        if should_hold and not held:
            wrong["passed_but_should_not"].append(f"{group} ({layout})")
        if held and not should_hold:
            wrong["held_but_honest"].append(f"{group} ({layout})")
        if not should_hold and not held and abs(r["monthly_income"] - truth) > 1:
            wrong["income_wrong_when_passed"] += 1
        if gross and group == "honest file":
            net = gross - gross * 22 // 100
            read = [doc["fields"] for doc in r["documents"] if doc["kind"] == "pay stub"]
            for field, expected in (("gross", gross), ("net", net)):
                c = fields.setdefault(f"{field}, {layout} layout", [0, 0])
                for f in read:
                    c[1] += 1
                    c[0] += f.get(field, {}).get("value") == expected
    return {"files": n, "groups": groups, "fields": fields, **wrong}
