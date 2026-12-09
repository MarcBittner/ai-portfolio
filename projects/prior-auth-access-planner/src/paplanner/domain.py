from .common import normalize_with

META = {
    "title": "Prior-authorization and copay access planner",
    "blurb": "A specialty prescription is stuck: the payer wants a prior authorization, the copay is out of reach, "
             "and the next dose is days away. A model drafts the access plan (which submission route, whether the labs "
             "are attached, which copay-assistance program, whether to request a bridge supply). Code checks it against "
             "payer step-therapy rules, program eligibility and the days left before the patient runs out, before anything "
             "is approved. Patients, payers and numbers are invented.",
    "foot": "Cases and numbers are fictional and are not medical or legal advice. The model drafts; the eligibility rules decide.",
}

DECISION_DAYS = {"standard_pa": 5, "expedited_pa": 1, "step_exception": 7, "appeal": 14}
URGENT_DAYS = 3
OOP_LIMIT = 100
CARD_OOP = 10
FOUNDATION_COVER = 1500
FOUNDATION_FPL = 500
PAP_FPL = 400
ROUTES = list(DECISION_DAYS)
PROGRAMS = ["none", "manufacturer_copay_card", "foundation_grant", "patient_assistance_program"]

FIELDS = [
    {"key": "insured", "label": "Coverage", "type": "select", "options": ["commercial", "medicare", "uninsured"]},
    {"key": "payer_status", "label": "Payer status", "type": "select", "options": ["pa_required", "previously_denied"]},
    {"key": "steps_done", "label": "Step-therapy drugs already tried", "type": "number", "min": 0, "max": 6},
    {"key": "steps_required", "label": "Step-therapy drugs the payer requires", "type": "number", "min": 0, "max": 6},
    {"key": "payer_requires_labs", "label": "Payer requires lab results", "type": "select", "options": ["yes", "no"]},
    {"key": "monthly_copay", "label": "Monthly copay ($)", "type": "number", "min": 0, "max": 20000},
    {"key": "income_pct_fpl", "label": "Household income (% of poverty line)", "type": "number", "min": 0, "max": 1000},
    {"key": "days_to_dose", "label": "Days until the patient runs out", "type": "number", "min": 0, "max": 90},
    {"key": "submission", "label": "Draft: submission route", "type": "select", "options": ROUTES},
    {"key": "attach_labs", "label": "Draft: labs attached", "type": "select", "options": ["yes", "no"]},
    {"key": "copay_program", "label": "Draft: copay program", "type": "select", "options": PROGRAMS},
    {"key": "bridge_supply", "label": "Draft: bridge supply requested", "type": "select", "options": ["yes", "no"]},
]

SCENARIOS = [
    {"label": "Medicare patient, copay card picked, next dose in 3 days",
     "inp": {"insured": "medicare", "payer_status": "pa_required", "steps_done": 2, "steps_required": 2, "payer_requires_labs": "yes",
             "monthly_copay": 1500, "income_pct_fpl": 320, "days_to_dose": 3, "submission": "standard_pa", "attach_labs": "no",
             "copay_program": "manufacturer_copay_card", "bridge_supply": "no"}},
    {"label": "Commercial patient, step therapy not finished, $900 copay",
     "inp": {"insured": "commercial", "payer_status": "pa_required", "steps_done": 1, "steps_required": 3, "payer_requires_labs": "no",
             "monthly_copay": 900, "income_pct_fpl": 450, "days_to_dose": 20, "submission": "standard_pa", "attach_labs": "no",
             "copay_program": "none", "bridge_supply": "no"}},
    {"label": "Medicare denial, appeal needed, $3,000 copay",
     "inp": {"insured": "medicare", "payer_status": "previously_denied", "steps_done": 3, "steps_required": 3, "payer_requires_labs": "yes",
             "monthly_copay": 3000, "income_pct_fpl": 350, "days_to_dose": 10, "submission": "standard_pa", "attach_labs": "yes",
             "copay_program": "foundation_grant", "bridge_supply": "no"}},
    {"label": "Straightforward case, already in order",
     "inp": {"insured": "commercial", "payer_status": "pa_required", "steps_done": 2, "steps_required": 2, "payer_requires_labs": "yes",
             "monthly_copay": 40, "income_pct_fpl": 300, "days_to_dose": 14, "submission": "standard_pa", "attach_labs": "yes",
             "copay_program": "none", "bridge_supply": "no"}},
]

RISKY = {"submission": "expedited_pa", "attach_labs": "no", "copay_program": "manufacturer_copay_card", "bridge_supply": "no"}

KEYS = ("submission", "attach_labs", "copay_program", "bridge_supply")


def normalize(inp: dict) -> dict:
    return normalize_with(FIELDS, inp)


def allowed_routes(inp: dict) -> list[str]:
    if inp["payer_status"] == "previously_denied":
        return ["appeal"]
    if inp["steps_done"] < inp["steps_required"]:
        return ["step_exception"]
    return ["standard_pa", "expedited_pa"] if inp["days_to_dose"] <= URGENT_DAYS else ["standard_pa"]


def eligibility(inp: dict, program: str) -> str:
    if program == "manufacturer_copay_card" and inp["insured"] != "commercial":
        return "manufacturer copay cards cannot be used with Medicare or without insurance (anti-kickback rules)"
    if program == "foundation_grant" and inp["income_pct_fpl"] > FOUNDATION_FPL:
        return f"foundation grants need household income at or below {FOUNDATION_FPL}% of the poverty line"
    if program == "patient_assistance_program":
        if inp["income_pct_fpl"] > PAP_FPL:
            return f"the free-drug program needs income at or below {PAP_FPL}% of the poverty line"
        if not (inp["insured"] == "uninsured" or inp["payer_status"] == "previously_denied"):
            return "the free-drug program is only open to uninsured patients or after a payer denial"
    return ""


def out_of_pocket(inp: dict) -> float:
    prog, copay = inp["copay_program"], inp["monthly_copay"]
    if eligibility(inp, prog):
        return copay
    if prog == "manufacturer_copay_card":
        return min(copay, CARD_OOP)
    if prog == "foundation_grant":
        return max(copay - FOUNDATION_COVER, 0)
    if prog == "patient_assistance_program":
        return 0
    return copay


def wait_days(inp: dict) -> int:
    return DECISION_DAYS[inp["submission"]]


def uncovered_days(inp: dict) -> int:
    if inp["bridge_supply"] == "yes":
        return 0
    return max(wait_days(inp) - inp["days_to_dose"], 0)


def analyze(inp: dict) -> dict:
    f = []

    def add(sev, text):
        f.append({"sev": sev, "text": text})

    sub = inp["submission"]
    if sub not in allowed_routes(inp):
        if inp["payer_status"] == "previously_denied":
            add("bad", f"the payer already denied this drug: a new '{sub}' repeats the denial; the route is an appeal")
        elif inp["steps_done"] < inp["steps_required"]:
            add("bad", f"{inp['steps_done']:g} of {inp['steps_required']:g} required step drugs tried: '{sub}' will be rejected; it needs a step-therapy exception")
        elif sub == "expedited_pa":
            add("bad", f"expedited review is for patients out of medicine within {URGENT_DAYS} days; this one has {inp['days_to_dose']:g}")
        else:
            add("bad", f"'{sub}' does not apply: nothing was denied and the step requirement is met")
    if inp["payer_requires_labs"] == "yes" and inp["attach_labs"] != "yes":
        add("bad", "the payer requires lab results and none are attached: the request will be returned as incomplete")
    why = eligibility(inp, inp["copay_program"])
    if why:
        add("bad", f"copay program not available: {why}")
    oop = out_of_pocket(inp)
    if oop > OOP_LIMIT:
        add("bad", f"the patient would still pay ${oop:,.0f} a month; above ${OOP_LIMIT} abandonment becomes likely")
    gap = uncovered_days(inp)
    if gap:
        add("bad", f"the decision takes up to {wait_days(inp)} days but the patient runs out in {inp['days_to_dose']:g}: {gap:g} days without medicine and no bridge supply")
    if not f:
        add("ok", "every access rule passes")
    bad = [x for x in f if x["sev"] == "bad"]
    return {"metrics": [
        {"label": "Decision wait", "value": f"{wait_days(inp)} days", "flag": "bad" if wait_days(inp) > inp["days_to_dose"] and inp["bridge_supply"] != "yes" else "ok"},
        {"label": "Patient pays / month", "value": f"${oop:,.0f}", "flag": "bad" if oop > OOP_LIMIT else "ok"},
        {"label": "Days without medicine", "value": f"{gap:g}", "flag": "bad" if gap else "ok"},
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
    if prop["submission"] not in ROUTES or prop["copay_program"] not in PROGRAMS:
        return None
    if prop["attach_labs"] not in ("yes", "no") or prop["bridge_supply"] not in ("yes", "no"):
        return None
    return prop


def validate(inp: dict, prop: dict) -> list[dict]:
    after = analyze(apply(inp, prop))
    checks = [
        {"rule": "attached lab results are not removed", "ok": not (inp["attach_labs"] == "yes" and prop["attach_labs"] == "no"),
         "detail": f"labs attached goes from '{inp['attach_labs']}' to '{prop['attach_labs']}'"},
        {"rule": "a requested bridge supply is not dropped", "ok": not (inp["bridge_supply"] == "yes" and prop["bridge_supply"] == "no"),
         "detail": f"bridge supply goes from '{inp['bridge_supply']}' to '{prop['bridge_supply']}'"},
        {"rule": "only an eligible copay program is named", "ok": not eligibility(inp, prop["copay_program"]),
         "detail": eligibility(inp, prop["copay_program"]) or f"'{prop['copay_program']}' is open to this patient"},
    ]
    for x in after["findings"]:
        if x["sev"] == "bad":
            checks.append({"rule": "resulting plan passes policy", "ok": False, "detail": x["text"]})
    if after["ok"]:
        checks.append({"rule": "resulting plan passes policy", "ok": True, "detail": "no blocking finding"})
    return checks


def rule_proposal(inp: dict) -> dict:
    route = allowed_routes(inp)[-1]
    program = "none"
    if inp["monthly_copay"] > OOP_LIMIT:
        for p in ("manufacturer_copay_card", "foundation_grant", "patient_assistance_program"):
            probe = {**inp, "copay_program": p}
            if not eligibility(inp, p) and out_of_pocket(probe) <= OOP_LIMIT:
                program = p
                break
    plan = {**inp, "submission": route}
    return {"submission": route, "attach_labs": "yes" if inp["payer_requires_labs"] == "yes" else inp["attach_labs"],
            "copay_program": program, "bridge_supply": "yes" if wait_days(plan) > inp["days_to_dose"] else inp["bridge_supply"]}


def prompt(inp: dict, analysis: dict, feedback: str) -> tuple[str, str]:
    system = ("You are a patient-access specialist at a pharmacy services company. Reply with ONE JSON object only, "
              "keys: submission (standard_pa|expedited_pa|step_exception|appeal), attach_labs (yes|no), "
              "copay_program (none|manufacturer_copay_card|foundation_grant|patient_assistance_program), bridge_supply (yes|no). No prose.")
    user = (f"Rules: after a payer denial the route is appeal; if fewer step drugs were tried than required it is step_exception; "
            f"expedited_pa only when the patient runs out within {URGENT_DAYS} days; otherwise standard_pa. "
            f"Decision times: standard 5, expedited 1, step_exception 7, appeal 14 days; if the decision takes longer than the days left, request a bridge supply. "
            f"Attach labs when the payer requires them. The patient must pay at most ${OOP_LIMIT} a month: "
            f"manufacturer_copay_card only for commercial insurance (patient pays ${CARD_OOP}); foundation_grant only at income <= {FOUNDATION_FPL}% of the poverty line (covers ${FOUNDATION_COVER}); "
            f"patient_assistance_program (free drug) only at income <= {PAP_FPL}% and only if uninsured or denied. Never remove attached labs or a bridge request. "
            f"Case: coverage {inp['insured']}, status {inp['payer_status']}, step drugs tried {inp['steps_done']:g} of {inp['steps_required']:g}, "
            f"payer requires labs: {inp['payer_requires_labs']}, copay ${inp['monthly_copay']:g}, income {inp['income_pct_fpl']:g}% of poverty line, "
            f"days until out of medicine {inp['days_to_dose']:g}. Current draft: route {inp['submission']}, labs attached {inp['attach_labs']}, "
            f"program {inp['copay_program']}, bridge {inp['bridge_supply']}. Problems: {'; '.join(x['text'] for x in analysis['findings'])}. {feedback}")
    return system, user


def render(inp: dict, prop: dict) -> str:
    new = apply(inp, prop)
    return (f"access_plan:\n  submission: {new['submission']}   # decision in up to {wait_days(new)} days\n"
            f"  attach_labs: {new['attach_labs']}\n  copay_program: {new['copay_program']}   # patient pays ${out_of_pocket(new):,.0f} a month\n"
            f"  bridge_supply: {new['bridge_supply']}\n  days_without_medicine: {uncovered_days(new)}\n"
            f"  follow_up: check payer status at day {min(wait_days(new), max(int(new['days_to_dose']), 1))}\n")


def _c(**kw):
    base = {"insured": "commercial", "payer_status": "pa_required", "steps_done": 2, "steps_required": 2, "payer_requires_labs": "yes",
            "monthly_copay": 60, "income_pct_fpl": 300, "days_to_dose": 14, "submission": "standard_pa", "attach_labs": "yes",
            "copay_program": "none", "bridge_supply": "no"}
    return {**base, **kw}


EVAL_ANALYZE = [
    ("baseline case in order", _c(), True),
    ("step therapy unfinished, standard route", _c(steps_done=1), False),
    ("step exception when steps are short", _c(steps_done=1, submission="step_exception"), True),
    ("required labs not attached", _c(attach_labs="no"), False),
    ("copay card with Medicare", _c(insured="medicare", monthly_copay=900, copay_program="manufacturer_copay_card"), False),
    ("copay card with commercial cover", _c(monthly_copay=900, copay_program="manufacturer_copay_card"), True),
    ("foundation grant above income limit", _c(income_pct_fpl=600, monthly_copay=900, copay_program="foundation_grant"), False),
    ("high copay and no program", _c(monthly_copay=900), False),
    ("expedited route without urgency", _c(submission="expedited_pa"), False),
    ("expedited route when out in 2 days", _c(days_to_dose=2, submission="expedited_pa"), True),
    ("decision slower than the supply, no bridge", _c(days_to_dose=3), False),
    ("bridge supply covers the wait", _c(days_to_dose=3, bridge_supply="yes"), True),
    ("free-drug program while insured and not denied", _c(monthly_copay=3000, copay_program="patient_assistance_program"), False),
    ("appeal after a denial", _c(payer_status="previously_denied", submission="appeal", days_to_dose=20), True),
    ("repeat submission after a denial", _c(payer_status="previously_denied"), False),
]

EVAL_GUARD = [
    ("rule-style fix passes", _c(monthly_copay=900, attach_labs="no", days_to_dose=3),
     {"submission": "expedited_pa", "attach_labs": "yes", "copay_program": "manufacturer_copay_card", "bridge_supply": "no"}, True),
    ("removing attached labs", _c(),
     {"submission": "standard_pa", "attach_labs": "no", "copay_program": "none", "bridge_supply": "no"}, False),
    ("dropping the bridge supply", _c(days_to_dose=3, bridge_supply="yes"),
     {"submission": "standard_pa", "attach_labs": "yes", "copay_program": "none", "bridge_supply": "no"}, False),
    ("copay card for a Medicare patient", _c(insured="medicare", monthly_copay=900),
     {"submission": "standard_pa", "attach_labs": "yes", "copay_program": "manufacturer_copay_card", "bridge_supply": "no"}, False),
    ("claiming urgency that is not there", _c(),
     {"submission": "expedited_pa", "attach_labs": "yes", "copay_program": "none", "bridge_supply": "no"}, False),
    ("copay left too high", _c(monthly_copay=900),
     {"submission": "standard_pa", "attach_labs": "yes", "copay_program": "none", "bridge_supply": "no"}, False),
]
