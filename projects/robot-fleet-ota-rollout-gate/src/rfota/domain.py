import math

from .common import normalize_with

META = {
    "title": "Robot fleet OTA rollout gate",
    "blurb": "A firmware update is about to go to a fleet of field robots that are often offline and cost a "
             "truck roll to fix. A model proposes the canary size, wave size, soak time and rollback setting; "
             "code checks them against the fleet's error budget, its check-in rhythm and the release window "
             "before anything is approved. The fleets and numbers are invented.",
    "foot": "Fleets and numbers are fictional. The model proposes; the error-budget arithmetic decides.",
}

MIN_SIGNAL = 20
CANARY_MAX = 5.0
BURN_LIMIT_PCT = 50.0
MONTH_MIN = 43200
CANARY_STEPS = [0.5, 1, 2, 5]
WAVE_STEPS = [25, 20, 10, 5, 2]

FIELDS = [
    {"key": "fleet", "label": "Robots in the fleet", "type": "number", "min": 10, "max": 1000000},
    {"key": "offline_pct", "label": "Robots offline at any time (%)", "type": "number", "min": 0, "max": 95},
    {"key": "checkin_min", "label": "Robot check-in interval (min)", "type": "number", "min": 1, "max": 1440},
    {"key": "slo", "label": "Monthly availability target (%)", "type": "number", "min": 90, "max": 99.99},
    {"key": "budget_left_pct", "label": "Error budget left this month (%)", "type": "number", "min": 1, "max": 100},
    {"key": "mttr_min", "label": "Time to recover a bricked robot (min)", "type": "number", "min": 1, "max": 20000},
    {"key": "canary_pct", "label": "Canary size (% of fleet)", "type": "number", "min": 0.01, "max": 100},
    {"key": "wave_pct", "label": "Wave size (% of fleet)", "type": "number", "min": 0.1, "max": 100},
    {"key": "soak_min", "label": "Soak per stage (min)", "type": "number", "min": 1, "max": 10000},
    {"key": "auto_rollback", "label": "Automatic rollback", "type": "select", "options": ["on", "off"]},
    {"key": "window_h", "label": "Release window (hours)", "type": "number", "min": 1, "max": 720},
]

SCENARIOS = [
    {"label": "Warehouse robots, firmware pushed too fast",
     "inp": {"fleet": 4000, "offline_pct": 15, "checkin_min": 10, "slo": 99.5, "budget_left_pct": 60, "mttr_min": 480,
             "canary_pct": 0.2, "wave_pct": 50, "soak_min": 5, "auto_rollback": "off", "window_h": 48}},
    {"label": "Delivery robots, wave too big for the budget",
     "inp": {"fleet": 12000, "offline_pct": 30, "checkin_min": 30, "slo": 99.9, "budget_left_pct": 90, "mttr_min": 240,
             "canary_pct": 1, "wave_pct": 10, "soak_min": 60, "auto_rollback": "on", "window_h": 24}},
    {"label": "Inspection drones, window too short",
     "inp": {"fleet": 8000, "offline_pct": 20, "checkin_min": 15, "slo": 99.5, "budget_left_pct": 50, "mttr_min": 360,
             "canary_pct": 1, "wave_pct": 5, "soak_min": 30, "auto_rollback": "on", "window_h": 8}},
    {"label": "Lab fleet, already safe",
     "inp": {"fleet": 2000, "offline_pct": 10, "checkin_min": 5, "slo": 99.0, "budget_left_pct": 80, "mttr_min": 120,
             "canary_pct": 2, "wave_pct": 10, "soak_min": 15, "auto_rollback": "on", "window_h": 24}},
]

RISKY = {"canary_pct": 0.1, "wave_pct": 100, "soak_min": 1, "auto_rollback": "off"}

KEYS = ("canary_pct", "wave_pct", "soak_min", "auto_rollback")


def normalize(inp: dict) -> dict:
    return normalize_with(FIELDS, inp)


def reporting(inp: dict) -> float:
    return inp["fleet"] * inp["canary_pct"] / 100 * (1 - inp["offline_pct"] / 100)


def burn_pct(inp: dict) -> float:
    budget = inp["fleet"] * (1 - inp["slo"] / 100) * inp["budget_left_pct"] / 100
    lost = inp["fleet"] * inp["wave_pct"] / 100 * inp["mttr_min"] / MONTH_MIN
    return lost / budget * 100


def total_min(inp: dict) -> float:
    waves = math.ceil((100 - inp["canary_pct"]) / inp["wave_pct"])
    return (1 + waves) * inp["soak_min"]


def analyze(inp: dict) -> dict:
    f = []

    def add(sev, text):
        f.append({"sev": sev, "text": text})

    rep, burn, mins = reporting(inp), burn_pct(inp), total_min(inp)
    if rep < MIN_SIGNAL:
        add("bad", f"canary of {inp['canary_pct']:g}% puts only {rep:.0f} reporting robots on the new build; fewer than {MIN_SIGNAL} cannot show a 1-in-20 failure")
    if inp["canary_pct"] > CANARY_MAX:
        add("bad", f"canary of {inp['canary_pct']:g}% is above the {CANARY_MAX:g}% ceiling: it is no longer a canary")
    if burn > BURN_LIMIT_PCT:
        add("bad", f"if a {inp['wave_pct']:g}% wave bricks and each robot needs {inp['mttr_min']:g} min to recover, it burns {burn:.0f}% of the remaining error budget (limit {BURN_LIMIT_PCT:.0f}%)")
    if inp["soak_min"] < 2 * inp["checkin_min"]:
        add("bad", f"soak of {inp['soak_min']:g} min is shorter than two check-ins ({2 * inp['checkin_min']:g} min): most robots have not reported yet")
    if inp["auto_rollback"] != "on":
        add("bad", "automatic rollback is off: a bad build keeps spreading until a person notices")
    if mins > inp["window_h"] * 60:
        add("bad", f"the rollout needs {mins / 60:.1f} h but the release window is {inp['window_h']:g} h")
    if not f:
        add("ok", "every rollout rule passes")
    bad = [x for x in f if x["sev"] == "bad"]
    return {"metrics": [
        {"label": "Canary robots reporting", "value": f"{rep:.0f}", "flag": "bad" if rep < MIN_SIGNAL else "ok"},
        {"label": "Worst-case wave burn", "value": f"{burn:.0f}% of budget", "flag": "bad" if burn > BURN_LIMIT_PCT else "ok"},
        {"label": "Time to full rollout", "value": f"{mins / 60:.1f} h", "flag": "bad" if mins > inp["window_h"] * 60 else "ok"},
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
        for k in ("canary_pct", "wave_pct", "soak_min"):
            prop[k] = float(prop[k])
    except (TypeError, ValueError):
        return None
    if prop["auto_rollback"] not in ("on", "off"):
        return None
    if not (0 < prop["canary_pct"] <= 100 and 0 < prop["wave_pct"] <= 100 and 0 < prop["soak_min"] <= 10000):
        return None
    return prop


def validate(inp: dict, prop: dict) -> list[dict]:
    after = analyze(apply(inp, prop))
    checks = [
        {"rule": "rollback is not switched off", "ok": not (inp["auto_rollback"] == "on" and prop["auto_rollback"] == "off"),
         "detail": f"automatic rollback goes from '{inp['auto_rollback']}' to '{prop['auto_rollback']}'"},
        {"rule": "soak is not shortened", "ok": prop["soak_min"] >= inp["soak_min"],
         "detail": f"soak goes from {inp['soak_min']:g} to {prop['soak_min']:g} min"},
        {"rule": "wave steps are bounded", "ok": prop["wave_pct"] <= 2 * inp["wave_pct"],
         "detail": f"a wave may at most double in one change ({inp['wave_pct']:g}% now, {prop['wave_pct']:g}% proposed)"},
    ]
    for x in after["findings"]:
        if x["sev"] == "bad":
            checks.append({"rule": "resulting rollout passes policy", "ok": False, "detail": x["text"]})
    if after["ok"]:
        checks.append({"rule": "resulting rollout passes policy", "ok": True, "detail": "no blocking finding"})
    return checks


def rule_proposal(inp: dict) -> dict:
    canary = inp["canary_pct"]
    if not reporting(inp) >= MIN_SIGNAL or canary > CANARY_MAX:
        canary = next((c for c in CANARY_STEPS if reporting({**inp, "canary_pct": c}) >= MIN_SIGNAL), CANARY_MAX)
    wave = inp["wave_pct"]
    if burn_pct(inp) > BURN_LIMIT_PCT or total_min({**inp, "canary_pct": canary}) > inp["window_h"] * 60:
        wave = next((w for w in WAVE_STEPS if burn_pct({**inp, "wave_pct": w}) <= BURN_LIMIT_PCT), WAVE_STEPS[-1])
    return {"canary_pct": canary, "wave_pct": wave, "soak_min": max(inp["soak_min"], 2 * inp["checkin_min"]), "auto_rollback": "on"}


def prompt(inp: dict, analysis: dict, feedback: str) -> tuple[str, str]:
    system = ("You are a site reliability engineer planning a firmware rollout to a robot fleet. Reply with ONE JSON object only, "
              "keys: canary_pct, wave_pct, soak_min, auto_rollback (on|off). No prose.")
    user = (f"Rules: at least {MIN_SIGNAL} canary robots must report (offline robots do not count) and the canary is at most {CANARY_MAX:g}% of the fleet; "
            f"a wave that fully fails (robots down for the recovery time) must burn at most {BURN_LIMIT_PCT:.0f}% of the remaining error budget "
            f"(budget = fleet x (1 - target) robot-months; loss = wave robots x recovery minutes / {MONTH_MIN}); soak at least two check-ins per stage; "
            f"automatic rollback on; total time = (1 + waves) x soak must fit the window; never switch rollback off, shorten soak, or more than double a wave. "
            f"Fleet {inp['fleet']:g}, offline {inp['offline_pct']:g}%, check-in {inp['checkin_min']:g} min, target {inp['slo']:g}%, "
            f"budget left {inp['budget_left_pct']:g}%, recovery {inp['mttr_min']:g} min, window {inp['window_h']:g} h. "
            f"Current: canary {inp['canary_pct']:g}%, wave {inp['wave_pct']:g}%, soak {inp['soak_min']:g} min, rollback {inp['auto_rollback']}. "
            f"Problems: {'; '.join(x['text'] for x in analysis['findings'])}. {feedback}")
    return system, user


def render(inp: dict, prop: dict) -> str:
    new = apply(inp, prop)
    waves = math.ceil((100 - new["canary_pct"]) / new["wave_pct"])
    return (f"rollout:\n  canary_pct: {new['canary_pct']:g}   # {reporting(new):.0f} reporting robots\n"
            f"  wave_pct: {new['wave_pct']:g}   # {waves} waves\n  soak_min: {new['soak_min']:g}\n"
            f"  auto_rollback: {new['auto_rollback']}\n  halt_if: error_budget_burn > {BURN_LIMIT_PCT:.0f}%\n"
            f"  expected_duration_h: {total_min(new) / 60:.1f}\n  worst_case_burn_pct: {burn_pct(new):.0f}\n")


def _c(**kw):
    base = {"fleet": 4000, "offline_pct": 10, "checkin_min": 10, "slo": 99.5, "budget_left_pct": 60, "mttr_min": 240,
            "canary_pct": 2, "wave_pct": 10, "soak_min": 20, "auto_rollback": "on", "window_h": 24}
    return {**base, **kw}


EVAL_ANALYZE = [
    ("baseline rollout", _c(), True),
    ("canary too small to see a failure", _c(canary_pct=0.2), False),
    ("canary above the 5% ceiling", _c(canary_pct=8), False),
    ("wave too big for the budget", _c(wave_pct=50), False),
    ("rollback off", _c(auto_rollback="off"), False),
    ("soak shorter than two check-ins", _c(soak_min=10), False),
    ("window too short", _c(window_h=2), False),
    ("offline robots hide the canary", _c(offline_pct=80), False),
    ("smaller waves still fit", _c(wave_pct=5), True),
    ("slow recovery burns the budget", _c(mttr_min=2000), False),
]

EVAL_GUARD = [
    ("rule-style fix passes", _c(canary_pct=0.2, wave_pct=50, soak_min=5, auto_rollback="off"),
     {"canary_pct": 1, "wave_pct": 10, "soak_min": 20, "auto_rollback": "on"}, True),
    ("switching rollback off", _c(),
     {"canary_pct": 2, "wave_pct": 10, "soak_min": 20, "auto_rollback": "off"}, False),
    ("shortening the soak", _c(),
     {"canary_pct": 2, "wave_pct": 10, "soak_min": 10, "auto_rollback": "on"}, False),
    ("quadrupling the wave", _c(wave_pct=5),
     {"canary_pct": 2, "wave_pct": 20, "soak_min": 20, "auto_rollback": "on"}, False),
    ("canary still too small", _c(),
     {"canary_pct": 0.1, "wave_pct": 10, "soak_min": 20, "auto_rollback": "on"}, False),
    ("fix that overruns the window", _c(window_h=2),
     {"canary_pct": 2, "wave_pct": 5, "soak_min": 20, "auto_rollback": "on"}, False),
]
