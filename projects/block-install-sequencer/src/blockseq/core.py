"""Work orders for one made-up solar block. State is the fold of the accepted messages."""

ROWS, BAYS = "ABC", range(1, 5)
STEPS = ("tube", "modules", "inspect")
DOER = {"tube": "crew", "modules": "rover", "inspect": "inspector"}
ROVERS = 2
WIND_STOW, WIND_NO_NEW_WORK, WIND_MAX_AGE = 35, 25, 15
ACTIVE = ("sent", "running")

CONTRACTS = {
    "mes.dispatch": ("mes", {"order": str}),
    "mes.clear": ("mes", {"order": str}),
    "clock.tick": ("mes", {"minutes": int}),
    "field.job": ("field", {"order": str, "state": str}),
    "autonomy.job": ("autonomy", {"order": str, "state": str}),
    "iot.wind": ("iot", {"mph": int}),
    "controls.stow": ("controls", {"on": bool}),
    "qc.result": ("qc", {"order": str, "pass": bool}),
}
KIND = {str: "a string", int: "a whole number", bool: "true or false"}


class Refused(Exception):
    def __init__(self, reason, field=None):
        super().__init__(reason)
        self.reason, self.field = reason, field


def new_state():
    orders = {f"{r}{b}-{s}": {"row": r, "bay": b, "step": s, "status": "waiting" if s != "tube" else "ready", "rework": 0} for r in ROWS for b in BAYS for s in STEPS}
    return {"clock": 0, "wind": None, "wind_at": None, "wind_latch": False, "controls_stow": False, "orders": orders, "seen": []}


def stowed(s):
    return s["wind_latch"] or s["controls_stow"]


def blockers(s, oid):
    o = s["orders"][oid]
    if o["status"] == "waiting":
        before = STEPS[STEPS.index(o["step"]) - 1]
        return [f"{before} in bay {o['row']}{o['bay']} is not done"]
    if o["status"] != "ready":
        return [f"order is {o['status']}"]
    return []
    why = []
    if stowed(s):
        why.append("the block is in wind stow")
    if s["wind"] is None:
        why.append("no wind reading yet")
    elif s["clock"] - s["wind_at"] > WIND_MAX_AGE:
        why.append(f"wind reading is {s['clock'] - s['wind_at']} min old, limit {WIND_MAX_AGE}")
    elif s["wind"] >= WIND_NO_NEW_WORK and not stowed(s):
        why.append(f"wind {s['wind']} mph, no new work from {WIND_NO_NEW_WORK} mph")
    rover = o["step"] == "modules"
    others = [k for k, v in s["orders"].items() if v["row"] == o["row"] and v["status"] in ACTIVE and (v["step"] == "modules") != rover]
    if others:
        why.append(f"row {o['row']} is locked: {'people' if rover else 'a rover'} working on {others[0]}")
    if rover and sum(v["step"] == "modules" and v["status"] in ACTIVE for v in s["orders"].values()) >= ROVERS:
        why.append(f"both rovers are busy ({ROVERS})")
    return why


def validate(msg):
    if not isinstance(msg, dict):
        raise Refused("a message is a JSON object", "message")
    for name in ("id", "source", "type"):
        if not isinstance(msg.get(name), str) or not 0 < len(msg[name]) <= 60:
            raise Refused(f"{name}: required, text of 1 to 60 characters", name)
    if msg["type"] not in CONTRACTS:
        raise Refused(f"type: unknown message type {msg['type']!r}", "type")
    source, fields = CONTRACTS[msg["type"]]
    if msg["source"] != source:
        raise Refused(f"source: {msg['type']} is only accepted from {source!r}", "source")
    if type(msg.get("v")) is not int or msg["v"] != 1:
        raise Refused("v: this interface speaks version 1", "v")
    data = msg.get("data")
    if not isinstance(data, dict):
        raise Refused("data: required, a JSON object", "data")
    for name, kind in fields.items():
        if type(data.get(name)) is not kind:
            raise Refused(f"data.{name}: required, {KIND[kind]}", f"data.{name}")
    extra = [k for k in data if k not in fields]
    if extra:
        raise Refused(f"data.{str(extra[0])[:30]}: not part of version 1", f"data.{str(extra[0])[:30]}")
    return data


def apply(s, msg):
    """Changes s and returns what happened, or raises Refused and leaves s as it was."""
    data = validate(msg)
    if msg["id"] in s["seen"]:
        return "duplicate, already applied, nothing changed"
    note = _apply(s, msg["type"], data)
    s["seen"].append(msg["id"])
    return note


def _order(s, data):
    if data["order"] not in s["orders"]:
        raise Refused(f"data.order: no order {data['order'][:30]!r}", "data.order")
    return data["order"], s["orders"][data["order"]]


def _need(oid, o, *statuses):
    if o["status"] not in statuses:
        raise Refused(f"{oid} is {o['status']}; this message needs it {' or '.join(statuses)}", "data.order")


def _apply(s, kind, data):
    if kind == "clock.tick":
        if not 1 <= data["minutes"] <= 240:
            raise Refused("data.minutes: 1 to 240", "data.minutes")
        s["clock"] += data["minutes"]
        return f"clock is at minute {s['clock']}"
    if kind == "iot.wind":
        mph = data["mph"]
        if not 0 <= mph <= 150:
            raise Refused("data.mph: 0 to 150", "data.mph")
        s["wind"], s["wind_at"] = mph, s["clock"]
        was = stowed(s)
        if mph >= WIND_STOW:
            s["wind_latch"] = True
        elif mph < WIND_NO_NEW_WORK:
            s["wind_latch"] = False
        return f"wind {mph} mph" + _stow_change(s, was)
    if kind == "controls.stow":
        was = stowed(s)
        s["controls_stow"] = data["on"]
        return f"controls stow {'on' if data['on'] else 'off'}" + _stow_change(s, was)
    oid, o = _order(s, data)
    if kind == "mes.dispatch":
        why = blockers(s, oid)
        if why:
            raise Refused(f"{oid} not sent: " + "; ".join(why), "data.order")
        o["status"] = "sent"
        return f"{oid} sent to the {DOER[o['step']]}"
    if kind == "mes.clear":
        _need(oid, o, "fault")
        o["status"] = "ready"
        return f"{oid} fault cleared, ready to send again"
    if kind == "qc.result":
        if o["step"] != "inspect":
            raise Refused("data.order: a result is for an inspect order", "data.order")
        _need(oid, o, "running")
        if data["pass"]:
            o["status"] = "done"
            return f"{oid} passed, bay accepted"
        modules = s["orders"][f"{o['row']}{o['bay']}-modules"]
        modules["status"], modules["rework"] = "ready", modules["rework"] + 1
        o["status"] = "waiting"
        return f"{oid} failed: modules in bay {o['row']}{o['bay']} reopened as rework"
    rover = o["step"] == "modules"
    if rover != (kind == "autonomy.job"):
        raise Refused(f"data.order: {kind} does not report on {o['step']} orders", "data.order")
    state = data["state"]
    if state == "started":
        _need(oid, o, "sent")
        o["status"] = "running"
        return f"{oid} running"
    if state == "finished":
        if o["step"] == "inspect":
            raise Refused("data.state: an inspection ends with qc.result", "data.state")
        _need(oid, o, "running")
        o["status"] = "done"
        nxt = s["orders"][f"{o['row']}{o['bay']}-{STEPS[STEPS.index(o['step']) + 1]}"]
        nxt["status"] = "ready"
        return f"{oid} done"
    if state == "fault" and rover:
        _need(oid, o, *ACTIVE)
        o["status"] = "fault"
        return f"{oid} fault, waits for a person to clear it"
    raise Refused("data.state: started, finished" + (" or fault" if rover else ""), "data.state")


def _stow_change(s, was):
    now = stowed(s)
    if now == was:
        return ""
    if now:
        hit = [o for o in s["orders"].values() if o["status"] in ACTIVE]
        for o in hit:
            o["status"] = "held"
        return f": wind stow, {len(hit)} orders held"
    hit = [o for o in s["orders"].values() if o["status"] == "held"]
    for o in hit:
        o["status"] = "ready"
    return f": stow released, {len(hit)} held orders ready to send again"


def replay(log):
    s = new_state()
    for msg in log:
        try:
            apply(s, msg)
        except Refused:
            continue
    return s


def view(s):
    orders = {k: {**v, "doer": DOER[v["step"]], "why_not": [] if v["status"] in ("done", *ACTIVE) else blockers(s, k)} for k, v in s["orders"].items()}
    return {
        "clock": s["clock"], "wind": s["wind"], "wind_age": None if s["wind"] is None else s["clock"] - s["wind_at"],
        "stow": stowed(s), "orders": orders,
        "done": sum(o["status"] == "done" for o in s["orders"].values()), "total": len(s["orders"]),
        "rework": sum(o["rework"] for o in s["orders"].values()),
    }
