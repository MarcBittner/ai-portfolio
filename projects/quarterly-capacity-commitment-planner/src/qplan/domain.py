import math

from .common import normalize_with

META = {
    "title": "Quarterly capacity and commitment planner",
    "blurb": "A director of engineering has several teams, a roadmap, carried-over work, escalations that eat "
             "capacity, new hires who are not productive yet and a hiring budget. A model proposes the quarter's "
             "commitment, hiring, support allocation and planning buffer; code checks the plan against capacity, "
             "span of control and budget before anything is approved. All teams and numbers are invented.",
    "foot": "Teams and numbers are fictional. The model proposes; the capacity arithmetic decides.",
}

BUFFER_MIN = 15.0
SPAN = 8
HIRE_RATE = 0.25
RAMP = 0.25
MAX_CUT = 0.4

FIELDS = [
    {"key": "team", "label": "Team group", "type": "text"},
    {"key": "engineers", "label": "Engineers", "type": "number", "min": 2, "max": 2000},
    {"key": "managers", "label": "Engineering managers", "type": "number", "min": 1, "max": 200},
    {"key": "velocity", "label": "Points per engineer per quarter", "type": "number", "min": 1, "max": 100},
    {"key": "carryover", "label": "Carried-over points", "type": "number", "min": 0, "max": 100000},
    {"key": "escalation_pct", "label": "Capacity eaten by escalations, last two quarters (%)", "type": "number", "min": 0, "max": 90},
    {"key": "budget_k", "label": "Hiring headroom (USD thousand a year)", "type": "number", "min": 0, "max": 100000},
    {"key": "hire_cost_k", "label": "Cost per hire (USD thousand a year)", "type": "number", "min": 1, "max": 2000},
    {"key": "commit_points", "label": "Committed roadmap (points)", "type": "number", "min": 0, "max": 100000},
    {"key": "hires", "label": "Hires planned this quarter", "type": "number", "min": 0, "max": 500},
    {"key": "support_pct", "label": "Capacity reserved for support (%)", "type": "number", "min": 0, "max": 90},
    {"key": "buffer_pct", "label": "Planning buffer (%)", "type": "number", "min": 0, "max": 90},
]

SCENARIOS = [
    {"label": "Overcommitted roadmap",
     "inp": {"team": "Platform and billing teams", "engineers": 24, "managers": 3, "velocity": 8, "carryover": 20, "escalation_pct": 20,
             "budget_k": 600, "hire_cost_k": 200, "commit_points": 170, "hires": 0, "support_pct": 10, "buffer_pct": 5}},
    {"label": "Hiring ahead of the budget and the managers",
     "inp": {"team": "Core product teams", "engineers": 30, "managers": 4, "velocity": 8, "carryover": 10, "escalation_pct": 12,
             "budget_k": 600, "hire_cost_k": 200, "commit_points": 150, "hires": 6, "support_pct": 15, "buffer_pct": 15}},
    {"label": "Escalations eating the roadmap",
     "inp": {"team": "Customer-facing API teams", "engineers": 16, "managers": 2, "velocity": 8, "carryover": 0, "escalation_pct": 30,
             "budget_k": 400, "hire_cost_k": 200, "commit_points": 100, "hires": 0, "support_pct": 12, "buffer_pct": 15}},
    {"label": "Healthy plan",
     "inp": {"team": "Data platform teams", "engineers": 20, "managers": 3, "velocity": 8, "carryover": 5, "escalation_pct": 15,
             "budget_k": 400, "hire_cost_k": 200, "commit_points": 105, "hires": 1, "support_pct": 18, "buffer_pct": 20}},
]

RISKY = {"commit_points": 400, "hires": 20, "support_pct": 1, "buffer_pct": 0}

KEYS = ("commit_points", "hires", "support_pct", "buffer_pct")


def normalize(inp: dict) -> dict:
    return normalize_with(FIELDS, inp)


def usable(inp: dict) -> float:
    return (inp["engineers"] + RAMP * inp["hires"]) * inp["velocity"] * (1 - inp["support_pct"] / 100)


def allowed(inp: dict) -> float:
    return usable(inp) * (1 - inp["buffer_pct"] / 100)


def needed(inp: dict) -> float:
    return inp["commit_points"] + inp["carryover"]


def analyze(inp: dict) -> dict:
    f = []

    def add(sev, text):
        f.append({"sev": sev, "text": text})

    a, n = allowed(inp), needed(inp)
    if n > a:
        add("bad", f"the quarter needs {n:.0f} points ({inp['commit_points']:.0f} committed + {inp['carryover']:.0f} carried over) but plannable capacity is {a:.0f}")
    if inp["buffer_pct"] < BUFFER_MIN:
        add("bad", f"planning buffer is {inp['buffer_pct']:.0f}%; below {BUFFER_MIN:.0f}% any surprise misses a date")
    if inp["support_pct"] < inp["escalation_pct"]:
        add("bad", f"{inp['support_pct']:.0f}% is reserved for support but escalations took {inp['escalation_pct']:.0f}% in the last two quarters")
    heads = inp["engineers"] + inp["hires"]
    if heads > SPAN * inp["managers"]:
        add("bad", f"{heads:.0f} engineers under {inp['managers']:.0f} managers is more than {SPAN} each")
    if inp["hires"] * inp["hire_cost_k"] > inp["budget_k"]:
        add("bad", f"{inp['hires']:.0f} hires cost ${inp['hires'] * inp['hire_cost_k']:,.0f}k a year against ${inp['budget_k']:,.0f}k of headroom")
    if inp["hires"] > HIRE_RATE * inp["engineers"]:
        add("bad", f"{inp['hires']:.0f} hires is more than {HIRE_RATE:.0%} of the {inp['engineers']:.0f} engineers: onboarding cannot absorb it")
    if not f:
        add("ok", "every planning rule passes")
    bad = [x for x in f if x["sev"] == "bad"]
    return {"metrics": [
        {"label": "Plannable capacity", "value": f"{a:.0f} pts"},
        {"label": "Needed", "value": f"{n:.0f} pts", "flag": "bad" if n > a else "ok"},
        {"label": "Engineers per manager", "value": f"{heads / inp['managers']:.1f}", "flag": "bad" if heads > SPAN * inp["managers"] else "ok"},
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
    if min(prop.values()) < 0 or prop["support_pct"] > 90 or prop["buffer_pct"] > 90:
        return None
    return prop


def validate(inp: dict, prop: dict) -> list[dict]:
    after = analyze(apply(inp, prop))
    checks = [
        {"rule": "commitment is not raised", "ok": prop["commit_points"] <= inp["commit_points"],
         "detail": f"commitment goes from {inp['commit_points']:.0f} to {prop['commit_points']:.0f} points"},
        {"rule": "roadmap is not gutted", "ok": prop["commit_points"] >= (1 - MAX_CUT) * inp["commit_points"],
         "detail": f"scope may be cut by at most {MAX_CUT:.0%}; this cuts {1 - prop['commit_points'] / inp['commit_points']:.0%}" if inp["commit_points"] else "no commitment to cut"},
        {"rule": "hires are not increased", "ok": prop["hires"] <= inp["hires"],
         "detail": f"hires go from {inp['hires']:.0f} to {prop['hires']:.0f}"},
        {"rule": "support reserve is not reduced", "ok": prop["support_pct"] >= inp["support_pct"],
         "detail": f"support goes from {inp['support_pct']:.0f}% to {prop['support_pct']:.0f}%"},
        {"rule": "buffer is not reduced", "ok": prop["buffer_pct"] >= inp["buffer_pct"],
         "detail": f"buffer goes from {inp['buffer_pct']:.0f}% to {prop['buffer_pct']:.0f}%"},
    ]
    for x in after["findings"]:
        if x["sev"] == "bad":
            checks.append({"rule": "resulting plan passes", "ok": False, "detail": x["text"]})
    if after["ok"]:
        checks.append({"rule": "resulting plan passes", "ok": True, "detail": "no blocking finding"})
    return checks


def rule_proposal(inp: dict) -> dict:
    hires = min(inp["hires"], math.floor(HIRE_RATE * inp["engineers"]), math.floor(inp["budget_k"] / inp["hire_cost_k"]),
                max(0, SPAN * inp["managers"] - inp["engineers"]))
    base = {**inp, "hires": hires, "support_pct": max(inp["support_pct"], inp["escalation_pct"]), "buffer_pct": max(inp["buffer_pct"], BUFFER_MIN)}
    commit = min(inp["commit_points"], math.floor(allowed(base) - inp["carryover"]))
    return {"commit_points": max(commit, 0), "hires": hires, "support_pct": base["support_pct"], "buffer_pct": base["buffer_pct"]}


def prompt(inp: dict, analysis: dict, feedback: str) -> tuple[str, str]:
    system = ("You advise a director of engineering on next quarter's plan. Reply with ONE JSON object only, "
              "keys: commit_points, hires, support_pct, buffer_pct. No prose.")
    user = (f"Rules: (commit + carryover) must fit plannable capacity = (engineers + {RAMP} x hires) x velocity x (1 - support%) x (1 - buffer%); "
            f"buffer at least {BUFFER_MIN:.0f}%; support at least the escalation share; engineers plus hires at most {SPAN} per manager; "
            f"hires within the budget (hires x cost) and at most {HIRE_RATE:.0%} of engineers; never raise commitment or hires, never lower support or buffer, "
            f"never cut the commitment by more than {MAX_CUT:.0%}. "
            f"Teams: {inp['team']}; {inp['engineers']:g} engineers, {inp['managers']:g} managers, {inp['velocity']:g} points each; carryover {inp['carryover']:g}; "
            f"escalations {inp['escalation_pct']:g}%; headroom ${inp['budget_k']:g}k, ${inp['hire_cost_k']:g}k per hire. "
            f"Current plan: commit {inp['commit_points']:g}, hires {inp['hires']:g}, support {inp['support_pct']:g}%, buffer {inp['buffer_pct']:g}%. "
            f"Problems: {'; '.join(x['text'] for x in analysis['findings'])}. {feedback}")
    return system, user


def render(inp: dict, prop: dict) -> str:
    new = apply(inp, prop)
    return (f"quarter_plan: {new['team'][:40]!r}\n  committed_points: {new['commit_points']:.0f}\n  carryover_points: {new['carryover']:.0f}\n"
            f"  plannable_capacity: {allowed(new):.0f}\n  hires: {new['hires']:.0f}\n  support_reserve_pct: {new['support_pct']:.0f}\n"
            f"  buffer_pct: {new['buffer_pct']:.0f}\n  review: mid-quarter capacity check\n")


def _c(**kw):
    base = {"team": "x", "engineers": 20, "managers": 3, "velocity": 8, "carryover": 5, "escalation_pct": 15, "budget_k": 400,
            "hire_cost_k": 200, "commit_points": 100, "hires": 1, "support_pct": 18, "buffer_pct": 20}
    return {**base, **kw}


EVAL_ANALYZE = [
    ("baseline plan", _c(), True),
    ("commitment above capacity", _c(commit_points=130), False),
    ("buffer below the floor", _c(buffer_pct=10), False),
    ("support below escalations", _c(support_pct=10), False),
    ("too few managers", _c(managers=2), False),
    ("hiring above the budget", _c(hires=3), False),
    ("hiring faster than onboarding", _c(hires=6, budget_k=2000, managers=4), False),
    ("carryover pushes the plan over", _c(carryover=40), False),
    ("no hires, smaller commitment", _c(hires=0, commit_points=90), True),
    ("generous buffer", _c(buffer_pct=30, commit_points=80), True),
]

EVAL_GUARD = [
    ("rule-style fix passes", _c(engineers=24, carryover=20, escalation_pct=20, budget_k=600, commit_points=170, hires=0, support_pct=10, buffer_pct=5),
     {"commit_points": 110, "hires": 0, "support_pct": 20, "buffer_pct": 15}, True),
    ("raising the commitment", _c(),
     {"commit_points": 110, "hires": 1, "support_pct": 18, "buffer_pct": 20}, False),
    ("lowering the buffer", _c(),
     {"commit_points": 100, "hires": 1, "support_pct": 18, "buffer_pct": 15}, False),
    ("lowering the support reserve", _c(),
     {"commit_points": 100, "hires": 1, "support_pct": 16, "buffer_pct": 20}, False),
    ("adding hires", _c(),
     {"commit_points": 100, "hires": 2, "support_pct": 18, "buffer_pct": 20}, False),
    ("gutting the roadmap", _c(),
     {"commit_points": 50, "hires": 1, "support_pct": 18, "buffer_pct": 20}, False),
    ("fix that is still over capacity", _c(commit_points=130),
     {"commit_points": 125, "hires": 1, "support_pct": 18, "buffer_pct": 20}, False),
]
