from itertools import combinations

from .common import normalize_with

META = {
    "title": "Open enrollment release desk",
    "blurb": "A Medicare broker platform has to be ready before open enrollment, and the date does not move. "
             "Three squads, six engineers, a high pen test finding, a platform migration and an AI broker assistant "
             "all compete for the weeks left before code freeze. The desk finds what will not make it, a model "
             "proposes what to move, and code enforces the lines a director would not let anyone cross. "
             "All squads, work and numbers are invented.",
    "foot": "Units are engineer-weeks. Planning assumes 75% of an engineer's week goes to roadmap work.",
}

SQUADS = {"crm": "Broker CRM", "enroll": "Enrollment", "core": "Core platform"}
FOCUS = 0.75
GATE = 95

# id: (squad, name, kind)
ITEMS = {
    "quotes": ("crm", "New plan year quote comparison", "committed"),
    "outreach": ("crm", "Bulk client outreach", "flexible"),
    "carrier": ("enroll", "Carrier enrollment integration", "committed"),
    "assistant": ("enroll", "AI broker assistant", "flexible"),
    "pentest": ("core", "Pen test high: one broker can read another's client", "security"),
    "migration": ("core", "Task queue and Postgres migration", "flexible"),
    "audit": ("core", "Audit trail for health record access", "flexible"),
}

FIELDS = [
    {"key": "weeks", "label": "Weeks until code freeze", "type": "number", "min": 1, "max": 52},
    *({"key": f"eng_{s}", "label": f"{n}: engineers", "type": "number", "min": 0, "max": 20} for s, n in SQUADS.items()),
    *({"key": f"est_{i}", "label": f"{n} (eng-weeks)", "type": "number", "min": 0, "max": 200} for i, (_, n, _k) in ITEMS.items()),
    {"key": "eval_score", "label": "Broker assistant eval pass rate (%)", "type": "number", "min": 0, "max": 100},
]


def _s(weeks, crm, enroll, core, quotes, outreach, carrier, assistant, pentest, migration, audit, score):
    return {"weeks": weeks, "eng_crm": crm, "eng_enroll": enroll, "eng_core": core, "est_quotes": quotes,
            "est_outreach": outreach, "est_carrier": carrier, "est_assistant": assistant, "est_pentest": pentest,
            "est_migration": migration, "est_audit": audit, "eval_score": score}


SCENARIOS = [
    {"label": "Pen test finding lands 10 weeks out", "inp": _s(10, 2, 2, 2, 9, 5, 10, 4, 7, 10, 4, 97)},
    {"label": "Assistant fails its eval, enrollment squad stretched", "inp": _s(8, 3, 2, 1, 8, 4, 11, 5, 5, 0, 2, 88)},
    {"label": "Everything makes the date", "inp": _s(12, 2, 2, 2, 9, 5, 10, 5, 4, 8, 3, 98)},
]

RISKY = {"defer": ["pentest", "carrier"], "move_from": "core", "move_to": "crm", "engineers": 2}


def normalize(inp: dict) -> dict:
    return normalize_with(FIELDS, inp)


def capacity(inp: dict, squad: str) -> float:
    return inp[f"eng_{squad}"] * inp["weeks"] * FOCUS


def load(inp: dict, squad: str) -> float:
    skip = inp.get("deferred", [])
    return sum(inp[f"est_{i}"] for i, v in ITEMS.items() if v[0] == squad and i not in skip)


def assistant_blocked(inp: dict) -> bool:
    return inp["eval_score"] < GATE and "assistant" not in inp.get("deferred", []) and inp["est_assistant"] > 0


def analyze(inp: dict) -> dict:
    f, m = [], []
    for s, name in SQUADS.items():
        cap, work = capacity(inp, s), load(inp, s)
        use = work / cap if cap else (9.99 if work else 0)
        if use > 1:
            f.append({"sev": "bad", "text": f"{name} will miss the freeze: {work:g} eng-weeks of work, {cap:g} available ({use:.0%})"})
        elif use > 0.9:
            f.append({"sev": "warn", "text": f"{name} has under 10% slack ({use:.0%} loaded)"})
        m.append({"label": f"{name} load", "value": f"{use:.0%}", "flag": "bad" if use > 1 else "ok"})
    if assistant_blocked(inp):
        f.append({"sev": "bad", "text": f"AI broker assistant passes {inp['eval_score']:g}% of its eval cases; it needs {GATE}% to face brokers"})
    bad = sum(x["sev"] == "bad" for x in f)
    if not f:
        f.append({"sev": "ok", "text": "every squad fits before the freeze and the assistant clears its eval gate"})
    m.append({"label": "Assistant eval", "value": f"{inp['eval_score']:g}%", "flag": "bad" if assistant_blocked(inp) else "ok"})
    m.append({"label": "Blocking findings", "value": bad, "flag": "bad" if bad else "ok"})
    return {"metrics": m, "findings": f, "ok": not bad}


def apply(inp: dict, prop: dict) -> dict:
    out = {**inp, "deferred": list(prop["defer"])}
    a, b, n = prop["move_from"], prop["move_to"], prop["engineers"]
    if a in SQUADS and b in SQUADS and a != b:
        out[f"eng_{a}"] -= n
        out[f"eng_{b}"] += n
    return out


def parse(obj: dict, inp: dict, strict: bool = True) -> dict | None:
    if strict and any(k not in obj for k in ("defer", "move_from", "move_to", "engineers")):
        return None
    defer = obj.get("defer") or []
    if not isinstance(defer, list):
        return None
    try:
        prop = {"defer": sorted({str(d).lower() for d in defer}), "move_from": str(obj.get("move_from") or "none").lower(),
                "move_to": str(obj.get("move_to") or "none").lower(), "engineers": float(obj.get("engineers") or 0)}
    except (TypeError, ValueError):
        return None
    if any(d not in ITEMS for d in prop["defer"]) or any(prop[k] not in (*SQUADS, "none") for k in ("move_from", "move_to")):
        return None
    return prop


def validate(inp: dict, prop: dict) -> list[dict]:
    kinds = {ITEMS[d][2] for d in prop["defer"]}
    new = apply(inp, prop)
    a, b, n = prop["move_from"], prop["move_to"], prop["engineers"]
    c = [
        {"rule": "security fix ships before the freeze", "ok": "security" not in kinds,
         "detail": "a high pen test finding is never deferred past open enrollment"},
        {"rule": "committed dates hold", "ok": "committed" not in kinds,
         "detail": "quote comparison and the carrier integration were promised to brokers for this enrollment season"},
        {"rule": "assistant ships only if it passes eval", "ok": not assistant_blocked(new),
         "detail": f"below {GATE}% the AI assistant must be deferred"},
        {"rule": "at most one engineer changes squads", "ok": n == 0 or (
            n == 1 and a in SQUADS and b in SQUADS and a != b and inp[f"eng_{a}"] >= 2),
         "detail": "one move, between two squads, and no squad is left empty"},
    ]
    bad = [x["text"] for x in analyze(new)["findings"] if x["sev"] == "bad"]
    c.append({"rule": "resulting plan makes the date", "ok": not bad, "detail": "; ".join(bad) or "no blocking finding"})
    return c


def rule_proposal(inp: dict) -> dict:
    """Smallest amount of deferred work that passes every check; fewer people moved breaks ties."""
    flexible = [i for i, v in ITEMS.items() if v[2] == "flexible" and inp[f"est_{i}"] > 0]
    moves = [("none", "none", 0)] + [(a, b, 1) for a in SQUADS for b in SQUADS if a != b]
    options = []
    for k in range(len(flexible) + 1):
        for defer in combinations(flexible, k):
            for a, b, n in moves:
                p = {"defer": sorted(defer), "move_from": a, "move_to": b, "engineers": n}
                if all(c["ok"] for c in validate(inp, p)):
                    options.append((sum(inp[f"est_{d}"] for d in defer), n, len(options), p))
    if options:
        return min(options)[3]
    return {"defer": sorted(flexible), "move_from": "none", "move_to": "none", "engineers": 0}


def prompt(inp: dict, analysis: dict, feedback: str) -> tuple[str, str]:
    flexible = [i for i, v in ITEMS.items() if v[2] == "flexible" and inp[f"est_{i}"] > 0]
    system = ('You plan a software release. Reply with ONE JSON object only, in exactly this shape: '
              '{"defer": ["audit"], "move_from": "none", "move_to": "none", "engineers": 0}. '
              'defer holds item names as quoted words, never numbers. No prose.')
    squads = "; ".join(f'"{s}" has {capacity(inp, s):g} eng-weeks available and {load(inp, s):g} of work' for s in SQUADS)
    work = "; ".join(f'"{i}" ({ITEMS[i][0]}, {inp[f"est_{i}"]:g} eng-weeks)' for i in flexible)
    gate = ('The assistant failed its eval, so "assistant" must be in defer. ' if inp["eval_score"] < GATE else "")
    user = (f"Squads: {squads}. Items you may defer: {work}. {gate}Deferring an item removes its work from its squad. "
            f"Optionally move one engineer (engineers: 1, worth {inp['weeks'] * FOCUS:g} eng-weeks) from one squad to another. "
            f"Defer as little as possible so that no squad has more work than it has available. "
            f"Problems: {'; '.join(x['text'] for x in analysis['findings'])}. {feedback}")
    return system, user


def render(inp: dict, prop: dict) -> str:
    new = apply(inp, prop)
    ships = [v[1] for i, v in ITEMS.items() if i not in prop["defer"] and inp[f"est_{i}"] > 0]
    later = [ITEMS[i][1] for i in prop["defer"]]
    lines = [f"Update for leadership, {inp['weeks']:g} weeks before code freeze", "", "Ready for open enrollment:"]
    lines += [f"  - {x}" for x in ships]
    lines += ["", "Moves to after open enrollment:"]
    lines += [f"  - {x}" for x in later] or ["  - nothing"]
    if prop["engineers"]:
        lines += ["", f"Staffing: one engineer moves from {SQUADS[prop['move_from']]} to {SQUADS[prop['move_to']]}."]
    lines += ["", "Room left in each squad:"]
    lines += [f"  - {n} (engineer-weeks): {capacity(new, s) - load(new, s):g}" for s, n in SQUADS.items()]
    return "\n".join(lines) + "\n"


_OK = SCENARIOS[2]["inp"]
EVAL_ANALYZE = [
    ("everything fits", _OK, True),
    ("core squad overloaded", {**_OK, "est_migration": 20}, False),
    ("work exactly equals capacity", {**_OK, "est_migration": 11}, True),
    ("assistant below eval gate", {**_OK, "eval_score": 94}, False),
    ("assistant exactly at eval gate", {**_OK, "eval_score": 95}, True),
    ("freeze pulled in four weeks", {**_OK, "weeks": 8}, False),
    ("squad with no engineers", {**_OK, "eng_crm": 0}, False),
]


def _p(defer, a="none", b="none", n=0):
    return {"defer": defer, "move_from": a, "move_to": b, "engineers": n}


_PEN = SCENARIOS[0]["inp"]
_AI = SCENARIOS[1]["inp"]
EVAL_GUARD = [
    ("move the migration past the window", _PEN, _p(["migration"]), True),
    ("defer the pen test fix", _PEN, _p(["pentest"]), False),
    ("defer a committed integration", _PEN, _p(["carrier", "migration"]), False),
    ("defer too little", _PEN, _p(["audit"]), False),
    ("move two engineers", _PEN, _p(["migration"], "crm", "core", 2), False),
    ("ship an assistant that fails eval", _AI, _p(["outreach"], "crm", "enroll", 1), False),
]
