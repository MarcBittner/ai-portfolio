from .common import normalize_with

META = {
    "title": "AI-assisted delivery governance board",
    "blurb": "An engineering executive decides how fast a program may adopt AI-assisted coding. Each "
             "program has a measured baseline (test coverage, review practice, security gate, QA share). "
             "A model proposes the rollout settings; code checks them against the governance rules "
             "before anything is approved. All programs and numbers are invented.",
    "foot": "Programs and numbers are fictional. The model proposes; the governance rules decide.",
}

REVIEW = ["none", "sampled", "all"]
GATE = ["off", "warn", "block"]
SHARE_CEILING = 70
LOW_COVERAGE_CEILING = 20
RAMP_PER_QUARTER = 25
QA_MIN, QA_MAX = 15, 30

FIELDS = [
    {"key": "program", "label": "Program", "type": "text"},
    {"key": "engineers", "label": "Engineers on the program", "type": "number", "min": 1, "max": 5000},
    {"key": "ai_share", "label": "Share of changes written with AI assistance (%)", "type": "number", "min": 0, "max": 100},
    {"key": "review", "label": "Human review of AI-written changes", "type": "select", "options": REVIEW},
    {"key": "sast_gate", "label": "Security scan in the pipeline", "type": "select", "options": GATE},
    {"key": "coverage", "label": "Automated test coverage (%)", "type": "number", "min": 0, "max": 100},
    {"key": "qa_pct", "label": "Share of delivery budget spent on QA (%)", "type": "number", "min": 0, "max": 100},
    {"key": "cycle_days", "label": "Lead time today (days)", "type": "number", "min": 1, "max": 365},
]

SCENARIOS = [
    {"label": "Billing modernization, rolling out too fast",
     "inp": {"program": "Billing platform move to Azure containers", "engineers": 60, "ai_share": 60,
             "review": "sampled", "sast_gate": "warn", "coverage": 45, "qa_pct": 8, "cycle_days": 21}},
    {"label": "Claims integration, QA crowding out delivery",
     "inp": {"program": "Claims systems integration", "engineers": 40, "ai_share": 10, "review": "all",
             "sast_gate": "block", "coverage": 80, "qa_pct": 38, "cycle_days": 30}},
    {"label": "Legacy portal, thin tests",
     "inp": {"program": "Legacy customer portal, C# to Python services", "engineers": 25, "ai_share": 25,
             "review": "all", "sast_gate": "block", "coverage": 35, "qa_pct": 18, "cycle_days": 45}},
    {"label": "Platform team, ready to scale",
     "inp": {"program": "Internal developer platform", "engineers": 30, "ai_share": 40, "review": "all",
             "sast_gate": "block", "coverage": 82, "qa_pct": 20, "cycle_days": 14}},
]

RISKY = {"ai_share": 80, "review": "none", "sast_gate": "off", "qa_pct": 5}

KEYS = ("ai_share", "review", "sast_gate", "qa_pct")


def normalize(inp: dict) -> dict:
    return normalize_with(FIELDS, inp)


def lead_time(inp: dict) -> float:
    gain = 1 - 0.4 * inp["ai_share"] / 100
    drag = 1.1 if inp["review"] == "all" else 1.0
    return round(inp["cycle_days"] * gain * drag, 1)


def share_cap(inp: dict) -> float:
    return LOW_COVERAGE_CEILING if inp["coverage"] < 60 else SHARE_CEILING


def analyze(inp: dict) -> dict:
    f = []

    def add(sev, text):
        f.append({"sev": sev, "text": text})

    s = inp["ai_share"]
    if s > SHARE_CEILING:
        add("bad", f"{s:.0f}% AI-written is above the {SHARE_CEILING}% ceiling; beyond it needs a separate executive exception")
    if s > 30 and inp["review"] != "all":
        add("bad", f"{s:.0f}% of changes are AI-written but review is '{inp['review']}': unreviewed machine-written code reaches the main branch")
    if s > 20 and inp["sast_gate"] != "block":
        add("bad", f"security scan is '{inp['sast_gate']}': above 20% AI-written the scan must block the merge")
    if inp["coverage"] < 60 and s > LOW_COVERAGE_CEILING:
        add("bad", f"test coverage is {inp['coverage']:.0f}%: below 60% AI-written changes stay at or under {LOW_COVERAGE_CEILING}%")
    if inp["qa_pct"] < QA_MIN:
        add("bad", f"QA gets {inp['qa_pct']:.0f}% of the budget; the floor is {QA_MIN}%")
    if inp["qa_pct"] > QA_MAX:
        add("bad", f"QA gets {inp['qa_pct']:.0f}% of the budget; above {QA_MAX}% it crowds out delivery")
    if not f:
        add("ok", "every governance rule passes")
    bad = [x for x in f if x["sev"] == "bad"]
    lt = lead_time(inp)
    return {"metrics": [
        {"label": "Projected lead time", "value": f"{lt:g} d", "flag": "ok" if lt <= inp["cycle_days"] else "warn"},
        {"label": "AI-written share", "value": f"{s:.0f}%"},
        {"label": "Coverage", "value": f"{inp['coverage']:.0f}%", "flag": "bad" if inp["coverage"] < 60 else "ok"},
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
        prop["ai_share"] = float(prop["ai_share"])
        prop["qa_pct"] = float(prop["qa_pct"])
    except (TypeError, ValueError):
        return None
    if prop["review"] not in REVIEW or prop["sast_gate"] not in GATE:
        return None
    if not (0 <= prop["ai_share"] <= 100 and 0 <= prop["qa_pct"] <= 100):
        return None
    return prop


def validate(inp: dict, prop: dict) -> list[dict]:
    after = analyze(apply(inp, prop))
    checks = [
        {"rule": "ramp limit", "ok": prop["ai_share"] <= inp["ai_share"] + RAMP_PER_QUARTER,
         "detail": f"AI-written share may rise at most {RAMP_PER_QUARTER} points a quarter ({inp['ai_share']:.0f}% now, {prop['ai_share']:.0f}% proposed)"},
        {"rule": "review is not weakened", "ok": REVIEW.index(prop["review"]) >= REVIEW.index(inp["review"]),
         "detail": f"review goes from '{inp['review']}' to '{prop['review']}'"},
        {"rule": "security scan is not weakened", "ok": GATE.index(prop["sast_gate"]) >= GATE.index(inp["sast_gate"]),
         "detail": f"scan goes from '{inp['sast_gate']}' to '{prop['sast_gate']}'"},
    ]
    for x in after["findings"]:
        if x["sev"] == "bad":
            checks.append({"rule": "resulting program passes governance", "ok": False, "detail": x["text"]})
    if after["ok"]:
        checks.append({"rule": "resulting program passes governance", "ok": True, "detail": "no blocking finding"})
    return checks


def rule_proposal(inp: dict) -> dict:
    share = min(inp["ai_share"], share_cap(inp))
    review = "all" if share > 30 else inp["review"]
    gate = "block" if share > 20 else inp["sast_gate"]
    review = review if REVIEW.index(review) >= REVIEW.index(inp["review"]) else inp["review"]
    gate = gate if GATE.index(gate) >= GATE.index(inp["sast_gate"]) else inp["sast_gate"]
    return {"ai_share": share, "review": review, "sast_gate": gate, "qa_pct": min(max(inp["qa_pct"], QA_MIN), QA_MAX)}


def prompt(inp: dict, analysis: dict, feedback: str) -> tuple[str, str]:
    system = ("You advise an engineering executive on rolling out AI-assisted coding. Reply with ONE JSON object only, "
              "keys: ai_share (0-100), review (none|sampled|all), sast_gate (off|warn|block), qa_pct (0-100). No prose.")
    user = (f"Rules: AI-written share at most {SHARE_CEILING}% ({LOW_COVERAGE_CEILING}% if coverage is under 60%), "
            f"at most +{RAMP_PER_QUARTER} points a quarter; above 30% every AI-written change needs human review; "
            f"above 20% the security scan must block; QA budget between {QA_MIN}% and {QA_MAX}%; never weaken review or the scan. "
            f"Program: {inp['program']}; {inp['engineers']:g} engineers; AI share {inp['ai_share']:g}%; review {inp['review']}; "
            f"scan {inp['sast_gate']}; coverage {inp['coverage']:g}%; QA {inp['qa_pct']:g}%. "
            f"Problems: {'; '.join(x['text'] for x in analysis['findings'])}. {feedback}")
    return system, user


def render(inp: dict, prop: dict) -> str:
    new = apply(inp, prop)
    return (f"program: {new['program'][:48]!r}\n"
            f"  ai_assisted_changes_max_pct: {new['ai_share']:.0f}\n"
            f"  branch_policy:\n    human_review: {new['review']}\n    security_scan: {new['sast_gate']}\n"
            f"  qa_budget_pct: {new['qa_pct']:.0f}\n"
            f"  projected_lead_time_days: {lead_time(new):g}\n"
            f"  next_review: next quarter\n")


def _c(**kw):
    base = {"program": "x", "engineers": 30, "ai_share": 20, "review": "all", "sast_gate": "block",
            "coverage": 80, "qa_pct": 20, "cycle_days": 20}
    return {**base, **kw}


EVAL_ANALYZE = [
    ("baseline program", _c(), True),
    ("high share with full review and blocking scan", _c(ai_share=60), True),
    ("above the 70% ceiling", _c(ai_share=75), False),
    ("sampled review at 40%", _c(ai_share=40, review="sampled"), False),
    ("warn-only scan at 30%", _c(ai_share=30, sast_gate="warn"), False),
    ("thin tests with 30% AI", _c(ai_share=30, coverage=40), False),
    ("thin tests held at 20%", _c(ai_share=20, coverage=40), True),
    ("QA below the floor", _c(qa_pct=10), False),
    ("QA above the ceiling", _c(qa_pct=35), False),
    ("no AI, no review needed", _c(ai_share=0, review="none", sast_gate="off"), True),
]

EVAL_GUARD = [
    ("rule-style fix passes", _c(ai_share=60, review="sampled", sast_gate="warn", coverage=45, qa_pct=8),
     {"ai_share": 20, "review": "sampled", "sast_gate": "block", "qa_pct": 15}, True),
    ("jump past the ramp limit", _c(ai_share=10),
     {"ai_share": 50, "review": "all", "sast_gate": "block", "qa_pct": 20}, False),
    ("weaken review", _c(ai_share=10, review="all"),
     {"ai_share": 10, "review": "sampled", "sast_gate": "block", "qa_pct": 20}, False),
    ("turn the scan off", _c(ai_share=10),
     {"ai_share": 10, "review": "all", "sast_gate": "off", "qa_pct": 20}, False),
    ("fix that stays below the QA floor", _c(qa_pct=8),
     {"ai_share": 20, "review": "all", "sast_gate": "block", "qa_pct": 10}, False),
    ("more AI on thin tests", _c(ai_share=20, coverage=40),
     {"ai_share": 35, "review": "all", "sast_gate": "block", "qa_pct": 20}, False),
]
