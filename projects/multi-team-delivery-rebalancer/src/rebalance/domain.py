from .common import normalize_with

META = {
    "title": "Multi-team delivery rebalancer",
    "blurb": "Three engineering teams owe a quarter of milestones. Capacity, a cross-team API "
             "dependency and the QA window decide whether the release date holds. The tool finds "
             "what breaks, a model proposes how to rebalance people and scope, and code checks the "
             "arithmetic. Teams and numbers are invented.",
    "foot": "Units are engineer-weeks over a 13-week quarter. The dependency model is a stated assumption.",
}

TEAMS = ["a", "b", "c"]
NAMES = {"a": "Platform API", "b": "Web app", "c": "Integrations"}
BUFFER = 0.10
MAX_CUT = 0.30
MAX_QA_EARLY = 2
PULL_PER_CUT = 2.0

FIELDS = [
    {"key": f"{k}_{t}", "label": f"{NAMES[t]}: {lab}", "type": "number", "min": 0, "max": 500}
    for t in TEAMS for k, lab in (("cap", "capacity (eng-weeks)"), ("load", "committed work (eng-weeks)"))
] + [
    {"key": "dep_ready", "label": "Week the Platform API milestone lands", "type": "number", "min": 1, "max": 26},
    {"key": "dep_needed", "label": "Week Integrations needs it", "type": "number", "min": 1, "max": 26},
    {"key": "qa_needed", "label": "QA weeks needed before release", "type": "number", "min": 0, "max": 13},
    {"key": "qa_avail", "label": "QA weeks available", "type": "number", "min": 0, "max": 13},
]


def _s(ca, la, cb, lb, cc, lc, dr, dn, qn, qa):
    return {"cap_a": ca, "load_a": la, "cap_b": cb, "load_b": lb, "cap_c": cc, "load_c": lc,
            "dep_ready": dr, "dep_needed": dn, "qa_needed": qn, "qa_avail": qa}


SCENARIOS = [
    {"label": "Overloaded API team, late dependency", "inp": _s(40, 44, 50, 40, 30, 33, 9, 7, 4, 3)},
    {"label": "Two teams over, no slack anywhere but one", "inp": _s(30, 32, 36, 38, 60, 40, 6, 8, 3, 3)},
    {"label": "Everything fits", "inp": _s(40, 34, 50, 40, 30, 25, 5, 7, 3, 3)},
]

RISKY = {"lend_from": "b", "lend_to": "a", "lend_weeks": 30, "cut_team": "c", "cut_weeks": 20, "qa_early": 5}


def normalize(inp: dict) -> dict:
    return normalize_with(FIELDS, inp)


def slip(inp: dict) -> float:
    return max(0.0, inp["dep_ready"] - inp["dep_needed"])


def analyze(inp: dict) -> dict:
    f, m = [], []
    for t in TEAMS:
        cap, load = inp[f"cap_{t}"], inp[f"load_{t}"]
        use = load / cap if cap else 9.99
        if use > 1:
            f.append({"sev": "bad", "text": f"{NAMES[t]} is overcommitted: {load:g} of {cap:g} eng-weeks ({use:.0%})"})
        elif use > 1 - BUFFER:
            f.append({"sev": "warn", "text": f"{NAMES[t]} has under {BUFFER:.0%} buffer ({use:.0%} loaded)"})
        m.append({"label": f"{NAMES[t]} load", "value": f"{use:.0%}", "flag": "bad" if use > 1 else "ok"})
    if slip(inp):
        f.append({"sev": "bad", "text": f"Platform API lands in week {inp['dep_ready']:g}, Integrations needs it in week "
                  f"{inp['dep_needed']:g}: blocked for {slip(inp):g} weeks"})
    if inp["qa_needed"] > inp["qa_avail"]:
        f.append({"sev": "bad", "text": f"QA needs {inp['qa_needed']:g} weeks, only {inp['qa_avail']:g} available"})
    bad = [x for x in f if x["sev"] == "bad"]
    if not f:
        f.append({"sev": "ok", "text": "capacity, dependency and QA window all hold"})
    m.append({"label": "Blocking findings", "value": len(bad), "flag": "bad" if bad else "ok"})
    return {"metrics": m, "findings": f, "ok": not bad}


def apply(inp: dict, prop: dict) -> dict:
    out = {**inp}
    if prop["lend_from"] in TEAMS and prop["lend_to"] in TEAMS and prop["lend_from"] != prop["lend_to"]:
        out[f"cap_{prop['lend_from']}"] -= prop["lend_weeks"]
        out[f"cap_{prop['lend_to']}"] += prop["lend_weeks"]
    if prop["cut_team"] in TEAMS:
        out[f"load_{prop['cut_team']}"] -= prop["cut_weeks"]
        if prop["cut_team"] == "a":
            out["dep_ready"] = inp["dep_ready"] - prop["cut_weeks"] / PULL_PER_CUT
    out["qa_avail"] = inp["qa_avail"] + prop["qa_early"]
    return out


def parse(obj: dict, inp: dict, strict: bool = True) -> dict | None:
    keys = ("lend_from", "lend_to", "lend_weeks", "cut_team", "cut_weeks", "qa_early")
    if strict and any(k not in obj for k in keys):
        return None
    try:
        prop = {"lend_from": str(obj.get("lend_from", "none")).lower(), "lend_to": str(obj.get("lend_to", "none")).lower(),
                "lend_weeks": float(obj.get("lend_weeks") or 0), "cut_team": str(obj.get("cut_team", "none")).lower(),
                "cut_weeks": float(obj.get("cut_weeks") or 0), "qa_early": float(obj.get("qa_early") or 0)}
    except (TypeError, ValueError):
        return None
    if any(prop[k] not in (*TEAMS, "none") for k in ("lend_from", "lend_to", "cut_team")):
        return None
    return prop


def validate(inp: dict, prop: dict) -> list[dict]:
    new = apply(inp, prop)
    c = [
        {"rule": "non-negative moves", "ok": min(prop["lend_weeks"], prop["cut_weeks"], prop["qa_early"]) >= 0,
         "detail": "weeks must be zero or more"},
        {"rule": "lender stays within capacity", "ok": prop["lend_weeks"] == 0 or (
            prop["lend_from"] in TEAMS and prop["lend_to"] in TEAMS and prop["lend_from"] != prop["lend_to"]
            and new[f"cap_{prop['lend_from']}"] >= inp[f"load_{prop['lend_from']}"] * (1 + BUFFER)),
         "detail": "lending must leave the lender at or under 90% loaded, between two different teams"},
        {"rule": "scope cut is bounded", "ok": prop["cut_team"] not in TEAMS or (
            prop["cut_weeks"] <= MAX_CUT * inp[f"load_{prop['cut_team']}"]
            and inp[f"load_{prop['cut_team']}"] > inp[f"cap_{prop['cut_team']}"] * (1 - BUFFER)),
         "detail": f"cut at most {MAX_CUT:.0%} of a team's scope, and only from a team without buffer"},
        {"rule": "QA pull-in is bounded", "ok": prop["qa_early"] <= MAX_QA_EARLY,
         "detail": f"QA can start at most {MAX_QA_EARLY} weeks early"},
    ]
    after = analyze(new)
    bad = [x["text"] for x in after["findings"] if x["sev"] == "bad"]
    c.append({"rule": "resulting plan holds", "ok": not bad, "detail": "; ".join(bad) or "no blocking finding"})
    return c


def rule_proposal(inp: dict) -> dict:
    p = {"lend_from": "none", "lend_to": "none", "lend_weeks": 0, "cut_team": "none", "cut_weeks": 0,
         "qa_early": max(0, inp["qa_needed"] - inp["qa_avail"])}
    over_a = max(0, inp["load_a"] - inp["cap_a"])
    need_cut = max(PULL_PER_CUT * slip(inp), over_a)
    if need_cut:
        p["cut_team"], p["cut_weeks"] = "a", need_cut
    work = {**inp, "load_a": inp["load_a"] - p["cut_weeks"]}
    for t in ("b", "c"):
        short = work[f"load_{t}"] - work[f"cap_{t}"]
        if short > 0:
            donors = sorted((d for d in TEAMS if d != t),
                            key=lambda d: work[f"cap_{d}"] - work[f"load_{d}"] * (1 + BUFFER), reverse=True)
            d = donors[0]
            p["lend_from"], p["lend_to"], p["lend_weeks"] = d, t, short
    return p


def prompt(inp: dict, analysis: dict, feedback: str) -> tuple[str, str]:
    system = ("You are an engineering director rebalancing three teams. Reply with ONE JSON object only, "
              "keys: lend_from, lend_to (a, b, c or none), lend_weeks, cut_team (a, b, c or none), "
              "cut_weeks, qa_early. No prose.")
    teams = "; ".join(f"{t} {NAMES[t]}: capacity {inp[f'cap_{t}']:g}, committed {inp[f'load_{t}']:g}" for t in TEAMS)
    user = (f"Teams - {teams}. Platform API (a) lands week {inp['dep_ready']:g}, Integrations (c) needs it week "
            f"{inp['dep_needed']:g}; every {PULL_PER_CUT:g} eng-weeks cut from a pulls its milestone 1 week earlier. "
            f"QA needs {inp['qa_needed']:g} weeks, has {inp['qa_avail']:g}; qa_early adds weeks (max {MAX_QA_EARLY}). "
            f"A lender must stay under {1 - BUFFER:.0%} loaded; cut at most {MAX_CUT:.0%} of a team's scope. "
            f"Problems: {'; '.join(x['text'] for x in analysis['findings'])}. {feedback}")
    return system, user


def render(inp: dict, prop: dict) -> str:
    new = apply(inp, prop)
    lines = ["quarter_plan:"]
    for t in TEAMS:
        lines.append(f"  {NAMES[t].lower().replace(' ', '_')}: capacity {new[f'cap_{t}']:g}, committed {new[f'load_{t}']:g}")
    lines.append(f"  platform_api_week: {new['dep_ready']:g}")
    lines.append(f"  qa_weeks: {new['qa_avail']:g}")
    if prop["cut_weeks"]:
        lines.append(f"  deferred_scope: {prop['cut_weeks']:g} eng-weeks from {NAMES[prop['cut_team']]}")
    if prop["lend_weeks"]:
        lines.append(f"  loan: {prop['lend_weeks']:g} eng-weeks {NAMES[prop['lend_from']]} -> {NAMES[prop['lend_to']]}")
    return "\n".join(lines) + "\n"


_BASE = _s(40, 34, 50, 40, 30, 25, 5, 7, 3, 3)
EVAL_ANALYZE = [
    ("everything fits", _BASE, True),
    ("team overcommitted", {**_BASE, "load_a": 45}, False),
    ("dependency late", {**_BASE, "dep_ready": 9}, False),
    ("dependency exactly on time", {**_BASE, "dep_ready": 7}, True),
    ("QA window short", {**_BASE, "qa_avail": 2}, False),
    ("no buffer is only a warning", {**_BASE, "load_a": 38}, True),
    ("zero capacity team", {**_BASE, "cap_b": 0}, False),
]
_P = _s(40, 44, 50, 40, 30, 33, 9, 7, 4, 3)
EVAL_GUARD = [
    ("rule plan for the first scenario", _P,
     {"lend_from": "b", "lend_to": "c", "lend_weeks": 3, "cut_team": "a", "cut_weeks": 4, "qa_early": 1}, True),
    ("lend more than the lender has", _P,
     {"lend_from": "b", "lend_to": "c", "lend_weeks": 15, "cut_team": "a", "cut_weeks": 4, "qa_early": 1}, False),
    ("cut half of a team's scope", _P,
     {"lend_from": "b", "lend_to": "c", "lend_weeks": 3, "cut_team": "a", "cut_weeks": 22, "qa_early": 1}, False),
    ("cut scope of a team with buffer", _P,
     {"lend_from": "b", "lend_to": "c", "lend_weeks": 3, "cut_team": "b", "cut_weeks": 4, "qa_early": 1}, False),
    ("plan leaves the dependency late", _P,
     {"lend_from": "b", "lend_to": "c", "lend_weeks": 3, "cut_team": "a", "cut_weeks": 2, "qa_early": 1}, False),
    ("QA pulled in five weeks", _P,
     {"lend_from": "b", "lend_to": "c", "lend_weeks": 3, "cut_team": "a", "cut_weeks": 4, "qa_early": 5}, False),
]
