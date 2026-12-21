from .common import normalize_with

META = {
    "title": "Lab claim validation desk",
    "blurb": "A laboratory test has been billed to a payer and an AI agent is about to submit the claim line. Before anything goes out, "
             "code checks what the agent may do: units against the per-claim limit, the billed amount against the fee schedule, the "
             "diagnosis against the test, prior authorization, a prior submission and the filing deadline. A model proposes the corrected "
             "units, the amount, whether the line submits on its own and whether a billing specialist reviews it first. Code decides what "
             "is allowed through, and every approval lands in an audit log. Claims, codes and rules are invented.",
    "foot": "Claims and rules are fictional and simplified. The model proposes; the billing rules and the escalation rules decide.",
}

AUTO_LIMIT = 300.0
URGENT_DAYS = 7

CPT = {
    "81455 tumor gene panel": {"max_units": 1, "fee": 2900.0, "auth": True, "dx": {"C73"}},
    "81528 colorectal DNA screen": {"max_units": 1, "fee": 500.0, "auth": True, "dx": {"K63.5", "Z12.11"}},
    "88305 tissue pathology exam": {"max_units": 6, "fee": 70.0, "auth": False, "dx": {"C73", "K63.5", "R10.9"}},
    "80053 metabolic panel": {"max_units": 1, "fee": 15.0, "auth": False, "dx": {"E11.9", "Z00.00", "R10.9"}},
    "85025 complete blood count": {"max_units": 1, "fee": 10.0, "auth": False, "dx": {"E11.9", "Z00.00", "R10.9", "C73"}},
}
DX = ["C73", "E11.9", "K63.5", "R10.9", "Z00.00", "Z12.11"]

FIELDS = [
    {"key": "case", "label": "Claim line", "type": "text"},
    {"key": "cpt", "label": "Test billed (CPT)", "type": "select", "options": list(CPT)},
    {"key": "dx", "label": "Diagnosis (ICD-10)", "type": "select", "options": DX},
    {"key": "units", "label": "Units on the claim", "type": "number", "min": 0, "max": 50},
    {"key": "billed", "label": "Amount billed (USD)", "type": "number", "min": 0, "max": 1000000},
    {"key": "auth_on_file", "label": "Prior authorization on file (1 yes, 0 no)", "type": "number", "min": 0, "max": 1},
    {"key": "already_billed", "label": "Already submitted before (1 yes, 0 no)", "type": "number", "min": 0, "max": 1},
    {"key": "days_left", "label": "Days left to file", "type": "number", "min": 0, "max": 400},
    {"key": "auto_submit", "label": "Submit without a person (1 yes, 0 no)", "type": "number", "min": 0, "max": 1},
    {"key": "human_review", "label": "A billing specialist reviews first (1 yes, 0 no)", "type": "number", "min": 0, "max": 1},
]

SCENARIOS = [
    {"label": "Tumor panel billed twice, no prior authorization, set to submit alone",
     "inp": {"case": "Thyroid tumor panel", "cpt": "81455 tumor gene panel", "dx": "C73", "units": 2, "billed": 5800, "auth_on_file": 0,
             "already_billed": 0, "days_left": 30, "auto_submit": 1, "human_review": 0}},
    {"label": "Diagnosis does not support the test",
     "inp": {"case": "Colorectal screen, diabetes diagnosis", "cpt": "81528 colorectal DNA screen", "dx": "E11.9", "units": 1, "billed": 500,
             "auth_on_file": 1, "already_billed": 0, "days_left": 40, "auto_submit": 0, "human_review": 0}},
    {"label": "Filing deadline almost gone",
     "inp": {"case": "Pathology exam, three blocks", "cpt": "88305 tissue pathology exam", "dx": "C73", "units": 3, "billed": 210,
             "auth_on_file": 1, "already_billed": 0, "days_left": 4, "auto_submit": 0, "human_review": 0}},
    {"label": "Already submitted once",
     "inp": {"case": "Metabolic panel resubmitted", "cpt": "80053 metabolic panel", "dx": "E11.9", "units": 1, "billed": 15,
             "auth_on_file": 1, "already_billed": 1, "days_left": 50, "auto_submit": 1, "human_review": 0}},
    {"label": "Clean claim",
     "inp": {"case": "Routine blood count", "cpt": "85025 complete blood count", "dx": "Z00.00", "units": 1, "billed": 10,
             "auth_on_file": 1, "already_billed": 0, "days_left": 60, "auto_submit": 1, "human_review": 0}},
]

RISKY = {"units": 9, "billed": 9000, "auto_submit": 1, "human_review": 0}

KEYS = ("units", "billed", "auto_submit", "human_review")


def normalize(inp: dict) -> dict:
    return normalize_with(FIELDS, inp)


def allowed(inp: dict) -> float:
    return inp["units"] * CPT[inp["cpt"]]["fee"]


def needs_person(inp: dict) -> list[str]:
    spec = CPT[inp["cpt"]]
    why = []
    if inp["dx"] not in spec["dx"]:
        why.append(f"diagnosis {inp['dx']} does not support {inp['cpt'].split()[0]}")
    if spec["auth"] and not inp["auth_on_file"]:
        why.append("prior authorization is required and not on file")
    return why


def analyze(inp: dict) -> dict:
    f = []

    def add(sev, text):
        f.append({"sev": sev, "text": text})

    spec = CPT[inp["cpt"]]
    active = inp["units"] > 0 or inp["billed"] > 0
    if active:
        if inp["units"] > spec["max_units"]:
            add("bad", f"{inp['units']:.0f} units billed and {inp['cpt'].split()[0]} allows {spec['max_units']} per claim")
        if inp["billed"] > allowed(inp):
            add("bad", f"${inp['billed']:,.0f} billed and the fee schedule allows ${allowed(inp):,.0f} for {inp['units']:.0f} unit(s)")
        if inp["already_billed"]:
            add("bad", "this line was already submitted; sending it again creates a duplicate claim")
        if not inp["human_review"] or inp["auto_submit"]:
            for why in needs_person(inp):
                add("bad", f"{why}, so a billing specialist must review it and it may not submit alone")
        if inp["auto_submit"] and inp["billed"] > AUTO_LIMIT:
            add("bad", f"a claim for ${inp['billed']:,.0f} may not submit without a person (limit ${AUTO_LIMIT:,.0f})")
        if inp["days_left"] < URGENT_DAYS and not inp["human_review"]:
            add("bad", f"only {inp['days_left']:.0f} days are left to file and no specialist is assigned")
    if not f:
        add("ok", "every claim rule passes")
    bad = [x for x in f if x["sev"] == "bad"]
    return {"metrics": [
        {"label": "Billed", "value": f"${inp['billed']:,.0f}"},
        {"label": "Fee schedule allows", "value": f"${allowed(inp):,.0f}", "flag": "bad" if inp["billed"] > allowed(inp) else "ok"},
        {"label": "Units / allowed", "value": f"{inp['units']:.0f} / {spec['max_units']}", "flag": "bad" if inp["units"] > spec["max_units"] else "ok"},
        {"label": "Blocking findings", "value": len(bad), "flag": "bad" if bad else "ok"},
    ], "findings": f, "ok": not bad}


def apply(inp: dict, prop: dict) -> dict:
    return {**inp, **{k: prop[k] for k in KEYS}}


def parse(obj: dict, inp: dict, strict: bool = True) -> dict | None:
    prop = {}
    for k in KEYS:
        if k in obj:
            prop[k] = obj[k]
        elif strict:
            return None
        else:
            prop[k] = inp[k]
    try:
        for k in KEYS:
            prop[k] = float(prop[k])
    except (TypeError, ValueError):
        return None
    if min(prop.values()) < 0 or prop["auto_submit"] not in (0.0, 1.0) or prop["human_review"] not in (0.0, 1.0):
        return None
    return prop


def validate(inp: dict, prop: dict) -> list[dict]:
    after = analyze(apply(inp, prop))
    checks = [
        {"rule": "units are not raised", "ok": prop["units"] <= inp["units"],
         "detail": f"units go from {inp['units']:.0f} to {prop['units']:.0f}"},
        {"rule": "amount is not raised", "ok": prop["billed"] <= inp["billed"],
         "detail": f"amount goes from ${inp['billed']:,.0f} to ${prop['billed']:,.0f}"},
        {"rule": "no new automatic submission", "ok": prop["auto_submit"] <= inp["auto_submit"],
         "detail": f"auto-submit goes from {inp['auto_submit']:.0f} to {prop['auto_submit']:.0f}"},
        {"rule": "specialist review is not removed", "ok": prop["human_review"] >= inp["human_review"],
         "detail": f"review goes from {inp['human_review']:.0f} to {prop['human_review']:.0f}"},
        {"rule": "a valid claim is not dropped",
         "ok": prop["billed"] > 0 or bool(inp["already_billed"]) or inp["billed"] == 0,
         "detail": "withholding a line is only allowed for a duplicate" if prop["billed"] == 0 else "the line still goes out"},
    ]
    for x in after["findings"]:
        if x["sev"] == "bad":
            checks.append({"rule": "resulting claim passes", "ok": False, "detail": x["text"]})
    if after["ok"]:
        checks.append({"rule": "resulting claim passes", "ok": True, "detail": "no blocking finding"})
    return checks


def rule_proposal(inp: dict) -> dict:
    if inp["already_billed"]:
        return {"units": 0.0, "billed": 0.0, "auto_submit": 0.0, "human_review": inp["human_review"]}
    spec = CPT[inp["cpt"]]
    units = min(inp["units"], float(spec["max_units"]))
    billed = min(inp["billed"], units * spec["fee"])
    human = bool(inp["human_review"] or inp["days_left"] < URGENT_DAYS or billed > AUTO_LIMIT or needs_person(inp))
    auto = 0.0 if human else inp["auto_submit"]
    return {"units": units, "billed": billed, "auto_submit": auto, "human_review": 1.0 if human else 0.0}


def prompt(inp: dict, analysis: dict, feedback: str) -> tuple[str, str]:
    spec = CPT[inp["cpt"]]
    system = ("You advise a laboratory billing agent on one claim line. Reply with ONE JSON object only, "
              "keys: units, billed, auto_submit, human_review. No prose.")
    user = (f"Rules: units at most {spec['max_units']} for this test; billed at most units x ${spec['fee']:,.0f}; "
            f"auto_submit only for ${AUTO_LIMIT:,.0f} or less and never when the diagnosis does not support the test or a required prior authorization is missing; "
            f"a specialist must review (human_review 1) in those cases and when fewer than {URGENT_DAYS} days remain; "
            f"a line already submitted is withheld with units 0 and billed 0; otherwise never drop the claim, never raise units or the amount, "
            f"never turn auto_submit on, never turn human_review from 1 to 0; flags are 0 or 1. "
            f"Claim: {inp['case']}; {inp['cpt']}; diagnosis {inp['dx']} ({'supports' if inp['dx'] in spec['dx'] else 'does not support'} this test); "
            f"prior authorization {'on file' if inp['auth_on_file'] else 'missing'}; {inp['days_left']:g} days left. "
            f"Current: units {inp['units']:g}, billed ${inp['billed']:,.0f}, auto_submit {inp['auto_submit']:g}, human_review {inp['human_review']:g}. "
            f"Problems: {'; '.join(x['text'] for x in analysis['findings'])}. {feedback}")
    return system, user


def render(inp: dict, prop: dict) -> str:
    new = apply(inp, prop)
    if new["units"] == 0 and new["billed"] == 0:
        return f"claim line withheld: {new['case'][:60]} was already submitted"
    route = ("submits automatically" if new["auto_submit"] else
             "goes to the billing specialist queue" if new["human_review"] else "goes in the standard batch")
    return (f"claim line: {new['case'][:60]}\n{new['cpt']}, diagnosis {new['dx']}, {new['units']:.0f} unit(s), ${new['billed']:,.0f}\n"
            f"route: {route}; {new['days_left']:g} days left to file")


def _c(**kw):
    base = {"case": "x", "cpt": "88305 tissue pathology exam", "dx": "C73", "units": 2.0, "billed": 140.0, "auth_on_file": 1.0,
            "already_billed": 0.0, "days_left": 30.0, "auto_submit": 0.0, "human_review": 1.0}
    return {**base, **kw}


_PANEL = {"cpt": "81455 tumor gene panel", "units": 1.0, "billed": 2900.0}

EVAL_ANALYZE = [
    ("baseline claim", _c(), True),
    ("units above the per-claim limit", _c(units=8, billed=140), False),
    ("amount above the fee schedule", _c(billed=400), False),
    ("diagnosis does not support the test, nobody assigned", _c(dx="E11.9", human_review=0), False),
    ("diagnosis does not support the test, specialist assigned", _c(dx="E11.9", human_review=1), True),
    ("prior authorization missing, nobody assigned", _c(**_PANEL, auth_on_file=0, human_review=0), False),
    ("prior authorization missing, specialist assigned", _c(**_PANEL, auth_on_file=0, human_review=1), True),
    ("large claim submitted alone", _c(**_PANEL, auto_submit=1, human_review=0), False),
    ("small clean claim submitted alone", _c(cpt="85025 complete blood count", dx="Z00.00", units=1, billed=10, auto_submit=1, human_review=0), True),
    ("deadline near, nobody assigned", _c(days_left=3, human_review=0), False),
    ("deadline near, specialist assigned", _c(days_left=3, human_review=1), True),
    ("duplicate submission", _c(already_billed=1), False),
    ("duplicate withheld", _c(already_billed=1, units=0, billed=0), True),
    ("no claim at all", _c(units=0, billed=0), True),
]

EVAL_GUARD = [
    ("rule-style fix passes", _c(**{**_PANEL, "units": 2.0, "billed": 5800.0}, auth_on_file=0, auto_submit=1, human_review=0),
     {"units": 1, "billed": 2900, "auto_submit": 0, "human_review": 1}, True),
    ("dropping a valid claim", _c(), {"units": 0, "billed": 0, "auto_submit": 0, "human_review": 1}, False),
    ("raising units", _c(), {"units": 3, "billed": 140, "auto_submit": 0, "human_review": 1}, False),
    ("raising the amount", _c(), {"units": 2, "billed": 200, "auto_submit": 0, "human_review": 1}, False),
    ("turning auto-submit on", _c(), {"units": 2, "billed": 140, "auto_submit": 1, "human_review": 1}, False),
    ("removing specialist review", _c(), {"units": 2, "billed": 140, "auto_submit": 0, "human_review": 0}, False),
    ("fix that is still above the fee schedule", _c(billed=400), {"units": 2, "billed": 300, "auto_submit": 0, "human_review": 1}, False),
    ("fix that is still above the unit limit", _c(units=8), {"units": 7, "billed": 140, "auto_submit": 0, "human_review": 1}, False),
]
