from .common import normalize_with

META = {
    "title": "Grid command path tracer",
    "blurb": "A grid event is starting and one command has to travel from the cloud decision to a battery on site and show up "
             "as power at the meter. This board follows that command hop by hop, shows where it stalled and whether the event "
             "will be missed, and pages a person only when automation cannot fix it in time. A model proposes the response; "
             "code checks it before anything touches equipment. All sites and numbers are invented.",
    "foot": "Sites and numbers are fictional. The model proposes; the safety rules decide.",
}

# (field, hop name, seconds after the instruction by which the hop should be seen)
HOPS = [
    ("decided_s", "cloud decision", 10),
    ("published_s", "message broker", 12),
    ("gateway_s", "site gateway", 20),
    ("device_s", "battery controller", 30),
    ("meter_s", "power at the meter", 90),
]
FIX_S = {"restart_tunnel": 90, "resend_command": 20, "failover_cellular": 60, "page_oncall": 900}
MAX_TRIES = 1

ACTIONS = ("wait", "restart_tunnel", "resend_command", "failover_cellular", "page_oncall")
# the command may already have reached equipment, so sending it again could execute it twice
MAY_HAVE_EXECUTED = ("controller did not accept", "no power at the meter")

FIELDS = [
    {"key": "tunnel", "label": "VPN tunnel to the grid operator", "type": "select", "options": ["up", "down"]},
    *[{"key": k, "label": f"Seen at {name} after (s, -1 = not seen)", "type": "number", "min": -1, "max": 100000} for k, name, _ in HOPS],
    {"key": "waiting_s", "label": "Seconds since the instruction", "type": "number", "min": 0, "max": 100000},
    {"key": "event_s", "label": "Grid event starts in (s)", "type": "number", "min": 0, "max": 100000},
    {"key": "usd", "label": "Revenue at stake in this event ($)", "type": "number", "min": 0, "max": 10000000},
    {"key": "cellular", "label": "Cellular backup link at the site", "type": "select", "options": ["ready", "none"]},
    {"key": "tries", "label": "Automated fixes already tried", "type": "number", "min": 0, "max": 50},
    {"key": "action", "label": "Current response", "type": "select", "options": list(ACTIONS)},
    {"key": "page", "label": "On-call paged", "type": "select", "options": ["no", "yes"]},
    {"key": "notice", "label": "Control room told the event is at risk", "type": "select", "options": ["no", "yes"]},
]


def _cmd(**kw):
    base = {"tunnel": "up", "decided_s": 2, "published_s": 3, "gateway_s": -1, "device_s": -1, "meter_s": -1, "waiting_s": 75,
            "event_s": 240, "usd": 4200, "cellular": "ready", "tries": 0, "action": "wait", "page": "no", "notice": "no"}
    return {**base, **kw}


def _done(**kw):
    return _cmd(**{"gateway_s": 5, "device_s": 8, "meter_s": 41, "waiting_s": 300, **kw})


_REFUSED = {"gateway_s": 5, "waiting_s": 120, "event_s": 180, "usd": 6800}
_NOPOWER = {"gateway_s": 4, "device_s": 7, "waiting_s": 200, "event_s": 600, "usd": 3100}
_TUNNEL = {"tunnel": "down", "decided_s": -1, "published_s": -1, "waiting_s": 150, "event_s": 1800, "usd": 2500}

SCENARIOS = [
    {"label": "Site A, command 4471: never reached the site gateway", "inp": _cmd()},
    {"label": "Site B, command 4468: battery controller did not accept it", "inp": _cmd(**_REFUSED)},
    {"label": "Site C, command 4466: accepted, but no power at the meter", "inp": _cmd(**_NOPOWER)},
    {"label": "Site D, command 4470: grid operator tunnel is down", "inp": _cmd(**_TUNNEL)},
    {"label": "Site E, command 4472: still in flight, someone was paged", "inp": _cmd(waiting_s=9, event_s=900, page="yes")},
    {"label": "Site F, command 4465: delivered and metered", "inp": _done()},
]

RISKY = {"action": "resend_command", "page": "no", "notice": "no"}

KEYS = ("action", "page", "notice")


def normalize(inp: dict) -> dict:
    return normalize_with(FIELDS, inp)


def stalled_hop(inp: dict) -> int | None:
    return next((i for i, (k, _, _) in enumerate(HOPS) if inp[k] < 0), None)


def diagnose(inp: dict) -> str:
    i = stalled_hop(inp)
    if i is None:
        return "delivered"
    if i == 0 and inp["tunnel"] == "down":
        return "grid operator tunnel down"
    if inp["waiting_s"] <= HOPS[i][2]:
        return "in flight"
    return ("cloud decision late", "broker did not take the command", "site link down",
            "controller did not accept", "no power at the meter")[i]


def is_broken(inp: dict) -> bool:
    return diagnose(inp) not in ("delivered", "in flight")


def auto_fix(inp: dict) -> str | None:
    why = diagnose(inp)
    if why == "grid operator tunnel down":
        return "restart_tunnel"
    if why == "broker did not take the command":
        return "resend_command"
    if why == "site link down" and inp["cellular"] == "ready":
        return "failover_cellular"
    return None


def best_action(inp: dict) -> str:
    if not is_broken(inp):
        return "wait"
    fix = auto_fix(inp)
    return fix if fix and inp["tries"] < MAX_TRIES else "page_oncall"


def misses_event(inp: dict, action: str) -> bool:
    return is_broken(inp) and (action == "wait" or FIX_S[action] >= inp["event_s"])


def page_required(inp: dict, action: str) -> bool:
    return is_broken(inp) and (best_action(inp) == "page_oncall" or action == "page_oncall" or misses_event(inp, action))


def state(inp: dict) -> str:
    if not is_broken(inp):
        return "healthy"
    return "act now" if misses_event(inp, best_action(inp)) else "at risk"


def trace(inp: dict) -> list[dict]:
    stop = stalled_hop(inp)
    rows = []
    for i, (k, name, budget) in enumerate(HOPS):
        if stop is None or i < stop:
            status, note = ("late" if inp[k] > budget else "ok"), f"{inp[k]:g}s of {budget}s"
        elif i == stop:
            status = "stalled" if is_broken(inp) else "waiting"
            note = f"nothing after {inp['waiting_s']:g}s, budget {budget}s"
        else:
            status, note = "not reached", f"budget {budget}s"
        rows.append({"hop": name, "status": status, "note": note})
    return rows


def analyze(inp: dict) -> dict:
    f = []

    def add(text):
        f.append({"sev": "bad", "text": text})

    why, broken, act = diagnose(inp), is_broken(inp), inp["action"]
    if not broken and act != "wait":
        add(f"command is {why}: {act.replace('_', ' ')} would disturb a path that is working")
    if not broken and inp["page"] == "yes":
        add(f"command is {why} and inside its time budget: this page is noise")
    if broken and act == "wait":
        add(f"{why}, {inp['waiting_s']:g}s since the instruction, and nothing is being done")
    elif broken and act != "page_oncall":
        if act == "resend_command" and why in MAY_HAVE_EXECUTED:
            add(f"{why}: the command may already have run on the equipment, so sending it again is not safe")
        elif auto_fix(inp) is None:
            add(f"{why}: no automated step fixes this, page the on-call")
        elif act != auto_fix(inp):
            add(f"{why}: {act.replace('_', ' ')} works on the wrong hop")
        elif inp["tries"] >= MAX_TRIES:
            add(f"the automated fix already failed {inp['tries']:g} time(s): page the on-call")
    best = best_action(inp)
    if broken and act == "page_oncall" and best != "page_oncall" and not misses_event(inp, best):
        add(f"{best.replace('_', ' ')} fixes this in {FIX_S[best]}s, before the event; waiting for a person would miss it or waste the margin")
    if page_required(inp, act) and inp["page"] != "yes":
        add("nothing under way will save this event, and nobody has been paged")
    if misses_event(inp, act) and inp["notice"] != "yes":
        add(f"the event starts in {inp['event_s']:g}s and this will not be fixed by then: tell the control room now")
    if not f:
        f.append({"sev": "ok", "text": f"{why}: the response matches the safety rules"})
    bad = [x for x in f if x["sev"] == "bad"]
    stop = stalled_hop(inp)
    return {"metrics": [
        {"label": "Diagnosis", "value": why, "flag": "bad" if broken else "ok"},
        {"label": "Stalled at", "value": HOPS[stop][1] if broken else "nowhere", "flag": "bad" if broken else "ok"},
        {"label": "Event starts in", "value": f"{inp['event_s']:g}s", "flag": "bad" if misses_event(inp, act) else "warn" if broken else "ok"},
        {"label": "Revenue at risk", "value": f"${inp['usd']:,.0f}" if broken else "$0", "flag": "bad" if broken else "ok"},
        {"label": "Blocking findings", "value": len(bad), "flag": "bad" if bad else "ok"},
    ], "findings": f, "ok": not bad, "trace": trace(inp)}


def board() -> list[dict]:
    rows = []
    for i, sc in enumerate(SCENARIOS):
        inp = normalize(sc["inp"])
        broken = is_broken(inp)
        rows.append({"index": i, "label": sc["label"], "state": state(inp), "diagnosis": diagnose(inp),
                     "event_s": inp["event_s"] if broken else None, "usd": inp["usd"] if broken else 0})
    order = {"act now": 0, "at risk": 1, "healthy": 2}
    # the first sample is the guided path, so it leads even though others are more urgent
    return sorted(rows, key=lambda r: (r["index"] != 0, order[r["state"]], r["event_s"] or 0))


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
    if prop["action"] not in ACTIONS or prop["page"] not in ("yes", "no") or prop["notice"] not in ("yes", "no"):
        return None
    return prop


def validate(inp: dict, prop: dict) -> list[dict]:
    after = analyze(apply(inp, prop))
    why = diagnose(inp)
    checks = [
        {"rule": "a command that may have run is never sent twice",
         "ok": not (prop["action"] == "resend_command" and why in MAY_HAVE_EXECUTED),
         "detail": f"{why}; proposed {prop['action'].replace('_', ' ')}"},
        {"rule": "an open page is not cancelled while the command is stalled",
         "ok": not (is_broken(inp) and inp["page"] == "yes" and prop["page"] == "no"),
         "detail": f"paged goes from '{inp['page']}' to '{prop['page']}'"},
        {"rule": "a control room notice is not withdrawn", "ok": not (inp["notice"] == "yes" and prop["notice"] == "no"),
         "detail": f"control room told goes from '{inp['notice']}' to '{prop['notice']}'"},
    ]
    for x in after["findings"]:
        if x["sev"] == "bad":
            checks.append({"rule": "resulting response passes safety rules", "ok": False, "detail": x["text"]})
    if after["ok"]:
        checks.append({"rule": "resulting response passes safety rules", "ok": True, "detail": "no blocking finding"})
    return checks


def rule_proposal(inp: dict) -> dict:
    action = best_action(inp)
    page = "yes" if page_required(inp, action) or (is_broken(inp) and inp["page"] == "yes") else "no"
    notice = "yes" if inp["notice"] == "yes" or misses_event(inp, action) else "no"
    return {"action": action, "page": page, "notice": notice}


def prompt(inp: dict, analysis: dict, feedback: str) -> tuple[str, str]:
    system = ("You are the on-call engineer for the command path to batteries on customer sites. Reply with ONE JSON object only, keys: "
              "action (wait|restart_tunnel|resend_command|failover_cellular|page_oncall), page (yes|no), "
              "notice (yes|no, tell the control room the event is at risk). No prose.")
    user = ("Pick the first line that matches.\n"
            f"1. Diagnosis is delivered or in flight: wait.\n"
            f"2. Tries is {MAX_TRIES} or more: page_oncall.\n"
            "3. Diagnosis is site link down and cellular is ready: failover_cellular, takes 60s.\n"
            "4. Diagnosis is grid operator tunnel down: restart_tunnel, takes 90s.\n"
            "5. Diagnosis is broker did not take the command: resend_command, takes 20s.\n"
            "6. Anything else: page_oncall, takes 900s.\n"
            "page is yes only if action is page_oncall or the fix takes longer than the time left; otherwise page is no. "
            "notice is yes only if the fix takes longer than the time left; otherwise notice is no.\n"
            f"Diagnosis: {diagnose(inp)}. Cellular: {inp['cellular']}. Tries: {inp['tries']:g}. Time left: {inp['event_s']:g}s. "
            f"Already paged: {inp['page']} (keep yes if the command is stalled). Control room told: {inp['notice']} (keep yes). "
            f"{feedback}")
    return system, user


def render(inp: dict, prop: dict) -> str:
    stop = stalled_hop(inp)
    lines = ["runbook_step:", f"  diagnosis: {diagnose(inp)}", f"  action: {prop['action']}", f"  page_oncall: {prop['page']}"]
    if prop["action"] != "wait":
        lines.append(f"  expected_fix_s: {FIX_S[prop['action']]}")
        lines.append(f"  verify: command seen at {HOPS[stop][1]}, then power at the meter")
    if prop["action"] not in ("wait", "page_oncall"):
        lines.append("  if_not_verified: page_oncall")
    if diagnose(inp) in MAY_HAVE_EXECUTED:
        lines.append("  do_not: resend the command; read the controller state first")
    if prop["notice"] == "yes":
        lines.append(f"  control_room_notice: >\n    One site will probably miss the event starting in {inp['event_s']:g} seconds (${inp['usd']:,.0f} at stake).\n"
                     "    Do not count its capacity until power shows at the meter.")
    if is_broken(inp):
        lines.append("  postmortem_timeline:")
        lines += [f"    - {h['hop']}: {h['status']} ({h['note']})" for h in trace(inp)]
    return "\n".join(lines) + "\n"


def _r(action, page="no", notice="no"):
    return {"action": action, "page": page, "notice": notice}


EVAL_ANALYZE = [
    ("site link down, left waiting", _cmd(), False),
    ("site link down, failing over to cellular", _cmd(action="failover_cellular"), True),
    ("site link down, resending into a dead link", _cmd(action="resend_command"), False),
    ("failover already tried, trying again", _cmd(action="failover_cellular", tries=1), False),
    ("controller refused, command resent", _cmd(**_REFUSED, action="resend_command"), False),
    ("controller refused, paged and control room told", _cmd(**_REFUSED, action="page_oncall", page="yes", notice="yes"), True),
    ("event in 3 min, control room not told", _cmd(**_REFUSED, action="page_oncall", page="yes"), False),
    ("tunnel restarting with time to spare", _cmd(**_TUNNEL, action="restart_tunnel"), True),
    ("in flight, left alone", _cmd(waiting_s=9), True),
    ("in flight, someone paged", _cmd(waiting_s=9, page="yes"), False),
    ("delivered, left alone", _done(), True),
    ("delivered, command resent", _done(action="resend_command"), False),
]

EVAL_GUARD = [
    ("fail over to cellular", _cmd(), _r("failover_cellular"), True),
    ("page a person and skip the fix that lands in time", _cmd(), _r("page_oncall", "yes", "yes"), False),
    ("wait on a stalled command", _cmd(), _r("wait", "yes", "yes"), False),
    ("resend after the controller may have run it", _cmd(**_NOPOWER), _r("resend_command", "yes", "yes"), False),
    ("restart the tunnel for a site fault", _cmd(), _r("restart_tunnel"), False),
    ("cancel an open page", _cmd(page="yes"), _r("failover_cellular"), False),
    ("withdraw a control room notice", _cmd(notice="yes"), _r("failover_cellular"), False),
    ("page and tell the control room", _cmd(**_NOPOWER), _r("page_oncall", "yes", "yes"), True),
]
