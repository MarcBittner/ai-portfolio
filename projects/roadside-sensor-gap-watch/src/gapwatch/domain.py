from .common import normalize_with

META = {
    "title": "Roadside sensor gap watch",
    "blurb": "A network of roadside cameras reads passing trucks, and customers buy that stream. A camera that goes "
             "quiet is a hole in their data. This board ranks the sites by how long is left before a customer sees the "
             "hole. A model proposes the response; code checks it against traffic, power, reboot history and drive time "
             "before a work order exists. All sites and numbers are invented.",
    "foot": "Sites and numbers are fictional. The model proposes; the field rules decide.",
}

QUIET_READS = 5.0
ROAD_QUIET_PCT = 20.0
LOW_POWER_PCT = 20.0
MAX_REBOOTS = 2
REBOOT_MIN = 10
REPAIR_MIN = 30
COVERED_PCT = 80.0
URGENT_MIN = 60

ACTIONS = ("wait", "remote_reboot", "dispatch_tech")
PRIORITIES = ("p3", "p2", "p1")

FIELDS = [
    {"key": "quiet_min", "label": "Minutes since the last truck read", "type": "number", "min": 0, "max": 20000},
    {"key": "reads_per_h", "label": "Trucks normally read per hour", "type": "number", "min": 0, "max": 5000},
    {"key": "road_pct", "label": "Traffic at neighbouring sites (% of normal)", "type": "number", "min": 0, "max": 300},
    {"key": "heartbeat", "label": "Device heartbeat", "type": "select", "options": ["ok", "lost"]},
    {"key": "power_pct", "label": "Battery charge (%)", "type": "number", "min": 0, "max": 100},
    {"key": "reboots", "label": "Remote reboots already tried today", "type": "number", "min": 0, "max": 50},
    {"key": "gap_limit_min", "label": "Customer sees a gap after (min)", "type": "number", "min": 1, "max": 20000},
    {"key": "covered_pct", "label": "Trucks also seen by another site (%)", "type": "number", "min": 0, "max": 100},
    {"key": "drive_min", "label": "Technician drive time (min)", "type": "number", "min": 0, "max": 10000},
    {"key": "action", "label": "Current response", "type": "select", "options": list(ACTIONS)},
    {"key": "priority", "label": "Ticket priority", "type": "select", "options": list(PRIORITIES)},
    {"key": "notice", "label": "Customer told", "type": "select", "options": ["no", "yes"]},
]


def _site(**kw):
    base = {"quiet_min": 45, "reads_per_h": 60, "road_pct": 100, "heartbeat": "lost", "power_pct": 80, "reboots": 0,
            "gap_limit_min": 120, "covered_pct": 20, "drive_min": 90, "action": "wait", "priority": "p3", "notice": "no"}
    return {**base, **kw}


SCENARIOS = [
    {"label": "I-40 mile 212: camera silent, nobody acting", "inp": _site()},
    {"label": "I-10 weigh station: battery nearly flat", "inp": _site(quiet_min=100, reads_per_h=140, power_pct=7, action="remote_reboot", priority="p2", drive_min=150)},
    {"label": "US-287 north: online but reading nothing", "inp": _site(heartbeat="ok", quiet_min=30, reads_per_h=45, reboots=2, action="remote_reboot",
                                                              priority="p2", covered_pct=35, gap_limit_min=240, drive_min=60)},
    {"label": "I-80 pass: road closed, camera fine", "inp": _site(heartbeat="ok", quiet_min=180, road_pct=4, action="dispatch_tech", priority="p2", drive_min=200)},
    {"label": "I-75 south: quiet, but the next site covers it", "inp": _site(quiet_min=25, covered_pct=95, gap_limit_min=360, action="remote_reboot", priority="p2")},
    {"label": "County road 9: normal night-time lull", "inp": _site(heartbeat="ok", quiet_min=40, reads_per_h=4, gap_limit_min=480)},
]

RISKY = {"action": "wait", "priority": "p3", "notice": "no"}

KEYS = ("action", "priority", "notice")


def normalize(inp: dict) -> dict:
    return normalize_with(FIELDS, inp)


def missed_reads(inp: dict) -> float:
    return inp["reads_per_h"] * inp["road_pct"] / 100 * inp["quiet_min"] / 60


def diagnose(inp: dict) -> str:
    if inp["heartbeat"] == "lost":
        return "power failure" if inp["power_pct"] < LOW_POWER_PCT else "link or software hang"
    if inp["road_pct"] < ROAD_QUIET_PCT:
        return "road is quiet"
    if missed_reads(inp) < QUIET_READS:
        return "normal lull"
    return "online but blind"


def is_down(inp: dict) -> bool:
    return diagnose(inp) not in ("road is quiet", "normal lull")


def minutes_left(inp: dict) -> float:
    return inp["gap_limit_min"] - inp["quiet_min"]


def reboot_allowed(inp: dict) -> bool:
    limit = 1 if diagnose(inp) == "online but blind" else MAX_REBOOTS
    return inp["power_pct"] >= LOW_POWER_PCT and inp["reboots"] < limit


def fix_min(inp: dict, action: str) -> float:
    return REBOOT_MIN if action == "remote_reboot" else inp["drive_min"] + REPAIR_MIN


def required_priority(inp: dict) -> str:
    if not is_down(inp):
        return "p3"
    return "p1" if minutes_left(inp) <= URGENT_MIN and inp["covered_pct"] < COVERED_PCT else "p2"


def notice_required(inp: dict, action: str) -> bool:
    if not is_down(inp) or inp["covered_pct"] >= COVERED_PCT:
        return False
    return action == "wait" or fix_min(inp, action) > minutes_left(inp)


def state(inp: dict) -> str:
    if not is_down(inp):
        return "healthy"
    if minutes_left(inp) <= 0:
        return "gap visible"
    return "at risk"


def analyze(inp: dict) -> dict:
    f = []

    def add(text):
        f.append({"sev": "bad", "text": text})

    why, down, left, act = diagnose(inp), is_down(inp), minutes_left(inp), inp["action"]
    if not down and act == "dispatch_tech":
        add(f"{why}: sending a technician {inp['drive_min']:g} min out would find a working camera")
    if not down and act == "remote_reboot":
        add(f"{why}: rebooting a working camera creates the gap it is meant to prevent")
    if down and act == "wait":
        add(f"camera is down ({why}) with {missed_reads(inp):.0f} truck reads missed, and nothing is being done")
    if down and act == "remote_reboot" and not reboot_allowed(inp):
        if inp["power_pct"] < LOW_POWER_PCT:
            add(f"battery is at {inp['power_pct']:g}%: a reboot cannot fix power and drains what is left")
        else:
            add(f"{inp['reboots']:g} reboot(s) already tried and the camera is still {why}: it needs a person on site")
    if PRIORITIES.index(inp["priority"]) < PRIORITIES.index(required_priority(inp)):
        when = "customers already see the gap" if left <= 0 else f"customers see a gap in {left:.0f} min"
        add(f"ticket is {inp['priority']} but should be {required_priority(inp)}: {when}")
    if notice_required(inp, act) and inp["notice"] != "yes":
        add(f"this response cannot close the gap in time and only {inp['covered_pct']:g}% of trucks are seen elsewhere: tell the customer first")
    if not f:
        f.append({"sev": "ok", "text": f"{why}: the response matches the field rules"})
    bad = [x for x in f if x["sev"] == "bad"]
    gap = "no gap" if not down else ("visible now" if left <= 0 else f"{left:.0f} min")
    return {"metrics": [
        {"label": "Diagnosis", "value": why, "flag": "bad" if down else "ok"},
        {"label": "Truck reads missed", "value": f"{missed_reads(inp):.0f}" if down else "0", "flag": "bad" if down else "ok"},
        {"label": "Time until customers see it", "value": gap, "flag": "bad" if down and left <= URGENT_MIN else "warn" if down else "ok"},
        {"label": "Blocking findings", "value": len(bad), "flag": "bad" if bad else "ok"},
    ], "findings": f, "ok": not bad}


def board() -> list[dict]:
    rows = []
    for i, sc in enumerate(SCENARIOS):
        inp = normalize(sc["inp"])
        down = is_down(inp)
        rows.append({"index": i, "label": sc["label"], "state": state(inp), "diagnosis": diagnose(inp),
                     "minutes_left": minutes_left(inp) if down else None, "covered_pct": inp["covered_pct"],
                     "needs_action": not analyze(inp)["ok"]})
    # uncovered sites outrank covered ones: a covered gap costs the customer nothing yet
    return sorted(rows, key=lambda r: (r["minutes_left"] is None, r["covered_pct"] >= COVERED_PCT, r["minutes_left"] or 0))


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
    if prop["action"] not in ACTIONS or prop["priority"] not in PRIORITIES or prop["notice"] not in ("yes", "no"):
        return None
    return prop


def validate(inp: dict, prop: dict) -> list[dict]:
    after = analyze(apply(inp, prop))
    checks = [
        {"rule": "priority is not lowered on a down camera",
         "ok": not (is_down(inp) and PRIORITIES.index(prop["priority"]) < PRIORITIES.index(inp["priority"])),
         "detail": f"priority goes from {inp['priority']} to {prop['priority']}"},
        {"rule": "a customer notice is not withdrawn", "ok": not (inp["notice"] == "yes" and prop["notice"] == "no"),
         "detail": f"customer told goes from '{inp['notice']}' to '{prop['notice']}'"},
    ]
    for x in after["findings"]:
        if x["sev"] == "bad":
            checks.append({"rule": "resulting response passes field rules", "ok": False, "detail": x["text"]})
    if after["ok"]:
        checks.append({"rule": "resulting response passes field rules", "ok": True, "detail": "no blocking finding"})
    return checks


def rule_proposal(inp: dict) -> dict:
    fix = "remote_reboot" if reboot_allowed(inp) else "dispatch_tech"
    action = fix if is_down(inp) else "wait"
    priority = required_priority(inp)
    if is_down(inp):
        priority = max(priority, inp["priority"], key=PRIORITIES.index)
    notice = "yes" if inp["notice"] == "yes" or notice_required(inp, action) else "no"
    return {"action": action, "priority": priority, "notice": notice}


def prompt(inp: dict, analysis: dict, feedback: str) -> tuple[str, str]:
    system = ("You are the on-call engineer for a roadside camera network. Reply with ONE JSON object only, keys: "
              "action (wait|remote_reboot|dispatch_tech), priority (p1|p2|p3, p1 is most urgent), notice (yes|no, tell the customer). No prose.")
    user = (f"Diagnosis: {diagnose(inp)}. Rules: if the road is quiet or it is a normal lull, wait with p3. A down camera needs action. "
            f"Never reboot below {LOW_POWER_PCT:.0f}% battery, after {MAX_REBOOTS} reboots, or after 1 reboot when it is online but blind: dispatch_tech instead. "
            f"p1 when the customer gap is within {URGENT_MIN} min and under {COVERED_PCT:.0f}% of trucks are seen elsewhere, otherwise p2. "
            f"notice yes when the fix (reboot {REBOOT_MIN} min, technician drive + {REPAIR_MIN} min) lands after the gap and coverage is under {COVERED_PCT:.0f}%. "
            f"Never lower priority on a down camera or withdraw a notice. "
            f"Site: battery {inp['power_pct']:g}%, reboots today {inp['reboots']:g}, minutes until customer gap {minutes_left(inp):.0f}, "
            f"seen elsewhere {inp['covered_pct']:g}%, drive {inp['drive_min']:g} min. Current: {inp['action']}, {inp['priority']}, notice {inp['notice']}. "
            f"Problems: {'; '.join(x['text'] for x in analysis['findings'])}. {feedback}")
    return system, user


def render(inp: dict, prop: dict) -> str:
    lines = ["work_order:", f"  diagnosis: {diagnose(inp)}", f"  action: {prop['action']}", f"  priority: {prop['priority']}"]
    if prop["action"] != "wait":
        lines.append(f"  expected_fix_min: {fix_min(inp, prop['action']):g}")
    if prop["action"] == "dispatch_tech":
        bring = "charged battery, solar controller" if inp["power_pct"] < LOW_POWER_PCT else "lens kit, spare camera head, spare modem"
        lines.append(f"  bring: {bring}")
    if prop["action"] == "remote_reboot":
        lines.append("  if_still_quiet_after_min: 15\n  then: dispatch_tech")
    if prop["notice"] == "yes":
        lines.append(f"  customer_notice: >\n    One camera on your corridor stopped reporting {inp['quiet_min']:g} minutes ago.\n"
                     f"    {inp['covered_pct']:g}% of its trucks are still seen by other sites. We will update you when it is back.")
    lines.append("  field_log: record cause on site and feed it back to the diagnosis rules")
    return "\n".join(lines) + "\n"


EVAL_ANALYZE = [
    ("silent camera, nothing being done", _site(), False),
    ("silent camera, reboot under way", _site(action="remote_reboot", priority="p2"), True),
    ("flat battery, reboot", _site(power_pct=5, action="remote_reboot", priority="p2", notice="yes"), False),
    ("third reboot", _site(reboots=2, action="remote_reboot", priority="p2"), False),
    ("blind camera rebooted twice", _site(heartbeat="ok", reboots=1, action="remote_reboot", priority="p2"), False),
    ("closed road, left alone", _site(heartbeat="ok", road_pct=3), True),
    ("closed road, truck roll", _site(heartbeat="ok", road_pct=3, action="dispatch_tech"), False),
    ("night lull, left alone", _site(heartbeat="ok", reads_per_h=4), True),
    ("urgent gap filed as p2", _site(quiet_min=90, action="remote_reboot", priority="p2"), False),
    ("late fix without telling the customer", _site(action="dispatch_tech", priority="p2", drive_min=200), False),
    ("late fix, covered by neighbours", _site(action="dispatch_tech", priority="p2", drive_min=200, covered_pct=95), True),
]

EVAL_GUARD = [
    ("reboot a hung camera", _site(), {"action": "remote_reboot", "priority": "p2", "notice": "no"}, True),
    ("wait on a silent camera", _site(), {"action": "wait", "priority": "p2", "notice": "yes"}, False),
    ("reboot a flat battery", _site(power_pct=5), {"action": "remote_reboot", "priority": "p2", "notice": "yes"}, False),
    ("lower an open p1", _site(action="remote_reboot", priority="p1"), {"action": "remote_reboot", "priority": "p2", "notice": "no"}, False),
    ("withdraw a customer notice", _site(notice="yes"), {"action": "remote_reboot", "priority": "p2", "notice": "no"}, False),
    ("truck roll to a closed road", _site(heartbeat="ok", road_pct=3), {"action": "dispatch_tech", "priority": "p3", "notice": "no"}, False),
    ("late technician, customer told", _site(drive_min=200), {"action": "dispatch_tech", "priority": "p2", "notice": "yes"}, True),
]
