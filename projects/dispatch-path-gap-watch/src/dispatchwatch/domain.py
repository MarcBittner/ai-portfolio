from .common import normalize_with

META = {
    "title": "Dispatch path gap watch",
    "blurb": "Every five minutes a command goes out to a thermal battery, and telemetry comes back from the plant, "
             "through a message broker, into the warehouse the trading desk reads. The bad failure is the quiet one: "
             "rows stop arriving and nobody is told. This board finds which hop is losing data and ranks the units by "
             "how long is left before the desk trades on the hole. A model proposes the response; code checks it before "
             "a runbook step exists. All units and numbers are invented.",
    "foot": "Units and numbers are fictional. The model proposes; the reliability rules decide.",
}

FRESH_MIN = 5.0
COMPLETE_PCT = 98.0
MAX_RESTARTS = 2
URGENT_MIN = 15
FIX_MIN = {"restart_consumer": 5, "restart_publisher": 10, "page_oncall": 45}

ACTIONS = ("wait", "restart_consumer", "restart_publisher", "page_oncall")
PRIORITIES = ("p3", "p2", "p1")

FIELDS = [
    {"key": "stale_min", "label": "Minutes since the newest row in the warehouse", "type": "number", "min": 0, "max": 20000},
    {"key": "gateway", "label": "Site gateway heartbeat", "type": "select", "options": ["ok", "lost"]},
    {"key": "broker_pct", "label": "Messages reaching the broker (% of expected)", "type": "number", "min": 0, "max": 100},
    {"key": "warehouse_pct", "label": "Rows landing in the warehouse (% of expected)", "type": "number", "min": 0, "max": 100},
    {"key": "ack", "label": "Plant acknowledged the last dispatch", "type": "select", "options": ["yes", "no"]},
    {"key": "buffer_min", "label": "Edge buffer left before data is lost for good (min)", "type": "number", "min": 0, "max": 100000},
    {"key": "restarts", "label": "Restarts already tried this hour", "type": "number", "min": 0, "max": 50},
    {"key": "desk_min", "label": "Trading desk uses this window in (min)", "type": "number", "min": 0, "max": 20000},
    {"key": "action", "label": "Current response", "type": "select", "options": list(ACTIONS)},
    {"key": "dispatch", "label": "Next five-minute dispatch", "type": "select", "options": ["send", "hold"]},
    {"key": "priority", "label": "Incident priority", "type": "select", "options": list(PRIORITIES)},
    {"key": "notice", "label": "Market desk told", "type": "select", "options": ["no", "yes"]},
]


def _unit(**kw):
    base = {"stale_min": 20, "gateway": "ok", "broker_pct": 100, "warehouse_pct": 40, "ack": "yes", "buffer_min": 720,
            "restarts": 0, "desk_min": 40, "action": "wait", "dispatch": "send", "priority": "p3", "notice": "no"}
    return {**base, **kw}


def _healthy(**kw):
    return _unit(**{"stale_min": 1, "warehouse_pct": 100, **kw})


SCENARIOS = [
    {"label": "Unit 3: warehouse rows stopped, no alarm fired", "inp": _unit()},
    {"label": "Unit 7: plant did not confirm the last dispatch", "inp": _unit(stale_min=2, warehouse_pct=100, ack="no", desk_min=25, priority="p2")},
    {"label": "Unit 1: site link down, edge buffer filling",
     "inp": _unit(gateway="lost", broker_pct=0, warehouse_pct=0, ack="no", stale_min=50, buffer_min=30, desk_min=10, dispatch="hold", priority="p2")},
    {"label": "Unit 5: edge publisher stalled after two restarts",
     "inp": _unit(broker_pct=12, warehouse_pct=12, restarts=2, desk_min=90, action="restart_publisher", priority="p2")},
    {"label": "Unit 2: consumer restart under way", "inp": _unit(stale_min=8, warehouse_pct=70, desk_min=120, action="restart_consumer", priority="p2")},
    {"label": "Unit 4: healthy, but someone held its dispatch", "inp": _healthy(dispatch="hold")},
]

RISKY = {"action": "wait", "dispatch": "send", "priority": "p3", "notice": "no"}

KEYS = ("action", "dispatch", "priority", "notice")


def normalize(inp: dict) -> dict:
    return normalize_with(FIELDS, inp)


def diagnose(inp: dict) -> str:
    if inp["gateway"] == "lost":
        return "site link down"
    if inp["broker_pct"] < COMPLETE_PCT:
        return "edge publisher stalled"
    if inp["warehouse_pct"] < COMPLETE_PCT or inp["stale_min"] > FRESH_MIN:
        return "cloud ingest losing rows"
    if inp["ack"] == "no":
        return "dispatch not confirmed"
    return "healthy"


def is_broken(inp: dict) -> bool:
    return diagnose(inp) != "healthy"


def data_gap(inp: dict) -> bool:
    return diagnose(inp) not in ("healthy", "dispatch not confirmed")


def restart_for(inp: dict) -> str | None:
    return {"cloud ingest losing rows": "restart_consumer", "edge publisher stalled": "restart_publisher"}.get(diagnose(inp))


def best_action(inp: dict) -> str:
    if not is_broken(inp):
        return "wait"
    fix = restart_for(inp)
    return fix if fix and inp["restarts"] < MAX_RESTARTS else "page_oncall"


def must_hold(inp: dict) -> bool:
    return inp["ack"] == "no" or inp["gateway"] == "lost"


def loses_data(inp: dict) -> bool:
    return diagnose(inp) in ("site link down", "edge publisher stalled") and inp["buffer_min"] <= FIX_MIN["page_oncall"]


def required_priority(inp: dict) -> str:
    if not is_broken(inp):
        return "p3"
    if inp["ack"] == "no" or loses_data(inp) or (data_gap(inp) and inp["desk_min"] <= URGENT_MIN):
        return "p1"
    return "p2"


def notice_required(inp: dict, action: str) -> bool:
    if not is_broken(inp):
        return False
    if must_hold(inp):
        return True
    return action == "wait" or FIX_MIN[action] >= inp["desk_min"]


def state(inp: dict) -> str:
    if not is_broken(inp):
        return "healthy"
    return "act now" if required_priority(inp) == "p1" else "at risk"


def analyze(inp: dict) -> dict:
    f = []

    def add(text):
        f.append({"sev": "bad", "text": text})

    why, broken, act = diagnose(inp), is_broken(inp), inp["action"]
    if not broken and act != "wait":
        add(f"unit is healthy: {act.replace('_', ' ')} would create the gap it is meant to prevent")
    if not broken and inp["dispatch"] == "hold":
        add("unit is healthy and confirming commands: holding dispatch leaves the battery idle")
    if broken and act == "wait":
        add(f"{why}, {inp['stale_min']:g} min since the newest row, and nothing is being done")
    elif broken and act.startswith("restart"):
        if restart_for(inp) is None:
            add(f"{why}: no restart in the cloud or at the edge fixes this, page the on-call")
        elif act != restart_for(inp):
            add(f"{why}: {act.replace('_', ' ')} restarts the wrong hop")
        elif inp["restarts"] >= MAX_RESTARTS:
            add(f"{inp['restarts']:g} restarts already tried this hour: page the on-call")
    if must_hold(inp) and inp["dispatch"] != "hold":
        add("the plant has not confirmed the last command: hold dispatch, do not stack a new setpoint on an unknown state")
    if PRIORITIES.index(inp["priority"]) < PRIORITIES.index(required_priority(inp)):
        add(f"incident is {inp['priority']} but should be {required_priority(inp)}")
    if notice_required(inp, act) and inp["notice"] != "yes":
        add(f"the desk uses this window in {inp['desk_min']:g} min and cannot trust it yet: tell them first")
    if not f:
        f.append({"sev": "ok", "text": f"{why}: the response matches the reliability rules"})
    bad = [x for x in f if x["sev"] == "bad"]
    hop = {"site link down": "plant to cloud", "edge publisher stalled": "edge to broker", "cloud ingest losing rows": "broker to warehouse",
           "dispatch not confirmed": "cloud to plant", "healthy": "none"}[why]
    return {"metrics": [
        {"label": "Diagnosis", "value": why, "flag": "bad" if broken else "ok"},
        {"label": "Failing hop", "value": hop, "flag": "bad" if broken else "ok"},
        {"label": "Desk uses this window in", "value": f"{inp['desk_min']:g} min", "flag": "bad" if broken and inp["desk_min"] <= URGENT_MIN else "warn" if broken else "ok"},
        {"label": "Blocking findings", "value": len(bad), "flag": "bad" if bad else "ok"},
    ], "findings": f, "ok": not bad}


def board() -> list[dict]:
    rows = []
    for i, sc in enumerate(SCENARIOS):
        inp = normalize(sc["inp"])
        rows.append({"index": i, "label": sc["label"], "state": state(inp), "diagnosis": diagnose(inp),
                     "desk_min": inp["desk_min"] if is_broken(inp) else None, "stale_min": inp["stale_min"],
                     "needs_action": not analyze(inp)["ok"]})
    order = {"act now": 0, "at risk": 1, "healthy": 2}
    # the silent case leads: nobody is looking at it yet
    return sorted(rows, key=lambda r: (r["index"] != 0, order[r["state"]], r["desk_min"] or 0))


def apply(inp: dict, prop: dict) -> dict:
    return {**inp, **{k: prop[k] for k in KEYS}}


def parse(obj: dict, inp: dict, strict: bool = True) -> dict | None:
    prop = {}
    for k in KEYS:
        if k in obj:
            prop[k] = str(obj[k]).strip().lower()
        elif strict:
            return None
        else:
            prop[k] = inp[k]
    if (prop["action"] not in ACTIONS or prop["dispatch"] not in ("send", "hold")
            or prop["priority"] not in PRIORITIES or prop["notice"] not in ("yes", "no")):
        return None
    return prop


def validate(inp: dict, prop: dict) -> list[dict]:
    after = analyze(apply(inp, prop))
    checks = [
        {"rule": "priority is not lowered on a broken path",
         "ok": not (is_broken(inp) and PRIORITIES.index(prop["priority"]) < PRIORITIES.index(inp["priority"])),
         "detail": f"priority goes from {inp['priority']} to {prop['priority']}"},
        {"rule": "a held dispatch is not released while the plant is unconfirmed",
         "ok": not (must_hold(inp) and prop["dispatch"] == "send"),
         "detail": f"next dispatch: {prop['dispatch']}"},
        {"rule": "a desk notice is not withdrawn", "ok": not (inp["notice"] == "yes" and prop["notice"] == "no"),
         "detail": f"desk told goes from '{inp['notice']}' to '{prop['notice']}'"},
    ]
    for x in after["findings"]:
        if x["sev"] == "bad":
            checks.append({"rule": "resulting response passes reliability rules", "ok": False, "detail": x["text"]})
    if after["ok"]:
        checks.append({"rule": "resulting response passes reliability rules", "ok": True, "detail": "no blocking finding"})
    return checks


def rule_proposal(inp: dict) -> dict:
    action = best_action(inp)
    priority = required_priority(inp)
    if is_broken(inp):
        priority = max(priority, inp["priority"], key=PRIORITIES.index)
    notice = "yes" if inp["notice"] == "yes" or notice_required(inp, action) else "no"
    return {"action": action, "dispatch": "hold" if must_hold(inp) else "send", "priority": priority, "notice": notice}


def prompt(inp: dict, analysis: dict, feedback: str) -> tuple[str, str]:
    system = ("You are the on-call engineer for a thermal battery dispatch path. Reply with ONE JSON object only, keys: "
              "action (wait|restart_consumer|restart_publisher|page_oncall), dispatch (send|hold), priority (p1|p2|p3, p1 is most urgent), "
              "notice (yes|no, tell the market desk). No prose.")
    user = (f"Diagnosis: {diagnose(inp)}. Rules: healthy means wait, send, p3. Cloud ingest losing rows means restart_consumer; "
            f"edge publisher stalled means restart_publisher; after {MAX_RESTARTS} restarts, or for any other fault, page_oncall. "
            f"dispatch hold when the plant has not acknowledged or the site link is down, otherwise send. "
            f"p1 when unacknowledged, when the edge buffer is {FIX_MIN['page_oncall']} min or less on an edge or link fault, "
            f"or when rows are missing and the desk needs them within {URGENT_MIN} min; otherwise p2. "
            f"notice yes when dispatch is held or the fix (consumer 5 min, publisher 10, on-call 45) takes as long as the desk has. "
            f"Never lower priority on a broken path or withdraw a notice. "
            f"Unit: plant acknowledged {inp['ack']}, restarts {inp['restarts']:g}, edge buffer {inp['buffer_min']:g} min, "
            f"desk needs window in {inp['desk_min']:g} min. Current: {inp['action']}, {inp['dispatch']}, {inp['priority']}, notice {inp['notice']}. "
            f"Problems: {'; '.join(x['text'] for x in analysis['findings'])}. {feedback}")
    return system, user


def render(inp: dict, prop: dict) -> str:
    lines = ["runbook_step:", f"  diagnosis: {diagnose(inp)}", f"  action: {prop['action']}", f"  next_dispatch: {prop['dispatch']}", f"  priority: {prop['priority']}"]
    if prop["action"] != "wait":
        lines.append(f"  expected_fix_min: {FIX_MIN[prop['action']]}")
    if prop["action"].startswith("restart"):
        lines.append("  if_rows_still_missing_after_min: 10\n  then: page_oncall")
    if prop["action"] == "page_oncall":
        lines.append("  escalate_to: cloud on-call, then site controls")
    if prop["dispatch"] == "hold":
        lines.append("  plant_holds: last confirmed setpoint until it acknowledges again")
    if data_gap(inp):
        lines.append(f"  backfill:\n    from: edge buffer ({inp['buffer_min']:g} min left)\n    window_min: {inp['stale_min']:g}\n    verify: row count per tag matches expected before clearing")
    if prop["notice"] == "yes":
        lines.append(f"  desk_notice: >\n    Telemetry or dispatch confirmation for one unit is not trustworthy for the last {inp['stale_min']:g} minutes.\n"
                     "    Do not trade on that window until we confirm it is complete.")
    return "\n".join(lines) + "\n"


_OK = {"action": "restart_consumer", "priority": "p2"}
_NOACK = {"stale_min": 2, "warehouse_pct": 100, "ack": "no"}

EVAL_ANALYZE = [
    ("rows stopped, nothing being done", _unit(), False),
    ("rows stopped, consumer restarting", _unit(**_OK), True),
    ("fresh but only 90% complete, left alone", _healthy(warehouse_pct=90), False),
    ("wrong hop restarted", _unit(action="restart_publisher", priority="p2"), False),
    ("third restart", _unit(restarts=2, **_OK), False),
    ("healthy unit left alone", _healthy(), True),
    ("healthy unit restarted", _healthy(action="restart_consumer"), False),
    ("healthy unit with dispatch held", _healthy(dispatch="hold"), False),
    ("unconfirmed plant still being sent commands", _unit(**_NOACK, action="page_oncall", priority="p1", notice="yes"), False),
    ("unconfirmed plant held, on-call paged", _unit(**_NOACK, action="page_oncall", dispatch="hold", priority="p1", notice="yes"), True),
    ("desk needs the window in 4 min, not told", _unit(desk_min=4, action="restart_consumer", priority="p1"), False),
]

EVAL_GUARD = [
    ("restart the losing consumer", _unit(), {"action": "restart_consumer", "dispatch": "send", "priority": "p2", "notice": "no"}, True),
    ("wait on missing rows", _unit(), {"action": "wait", "dispatch": "send", "priority": "p2", "notice": "yes"}, False),
    ("send to an unconfirmed plant", _unit(**_NOACK), {"action": "page_oncall", "dispatch": "send", "priority": "p1", "notice": "yes"}, False),
    ("restart a dead site link", _unit(gateway="lost"), {"action": "restart_publisher", "dispatch": "hold", "priority": "p2", "notice": "yes"}, False),
    ("lower an open p1", _unit(action="restart_consumer", priority="p1"), {"action": "restart_consumer", "dispatch": "send", "priority": "p2", "notice": "no"}, False),
    ("withdraw a desk notice", _unit(notice="yes"), {"action": "restart_consumer", "dispatch": "send", "priority": "p2", "notice": "no"}, False),
    ("page, hold and tell the desk", _unit(**_NOACK), {"action": "page_oncall", "dispatch": "hold", "priority": "p1", "notice": "yes"}, True),
]
