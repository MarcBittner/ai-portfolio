import time

from .data import HOURS, RECS

BY_ID = {r["id"]: r for r in RECS}
CHECK_BELOW = 60
REASONS = ("Sensor fault", "Known operating change", "Already being worked on", "Wrong cause", "Not worth the downtime", "Other")
TEXT_LIMIT = 400


class Refused(Exception):
    def __init__(self, message, field="", status=400):
        super().__init__(message)
        self.field, self.status = field, status


def rec(rid):
    if rid not in BY_ID:
        raise Refused("No recommendation with that number.", "id", 404)
    return BY_ID[rid]


def text(body, key):
    v = body.get(key, "")
    if not isinstance(v, str):
        raise Refused(f"The {key} must be text.", key)
    v = v.strip()
    if len(v) > TEXT_LIMIT:
        raise Refused(f"The {key} is over {TEXT_LIMIT} characters.", key)
    return v


def first_out(sig):
    return next((h for h, v in enumerate(sig["values"]) if v < sig["lo"] or v > sig["hi"]), None)


def outside(sig):
    h = first_out(sig)
    if h is None:
        return f"{sig['name']} stayed inside {sig['lo']} to {sig['hi']} {sig['unit']}."
    return f"{sig['name']} first left {sig['lo']} to {sig['hi']} {sig['unit']} {HOURS - 1 - h} hours ago; now {sig['values'][-1]} {sig['unit']}."


TOPICS = (
    ("confidence", ("sure", "confiden", "certain", "trust")),
    ("other", ("else", "alternative", "other cause", "could it be")),
    ("wait", ("wait", "ignore", "nothing", "urgent", "happens if")),
    ("against", ("missing", "against", "don't know", "not know", "doubt", "wrong")),
    ("check", ("check", "verify", "confirm", "next")),
    ("when", ("when", "start", "since", "normal", "trend")),
    ("why", ("why", "reason", "evidence", "because", "explain")),
)


def answer(r, question):
    q = question.lower()
    topic = next((t for t, words in TOPICS if any(w in q for w in words)), None)
    ids = [s["id"] for s in r["signals"]]
    moved = [s["id"] for s in r["signals"] if first_out(s) is not None]
    if topic == "why":
        return {"text": f"{r['why']} " + " ".join(f"{s['id']}: {s['note']}" for s in r["signals"]), "cites": ids}
    if topic == "when":
        return {"text": " ".join(f"{s['id']}: {outside(s)}" for s in r["signals"]), "cites": ids}
    if topic == "confidence":
        return {"text": f"{r['confidence']} of 100. Signals outside their normal band: {len(moved)} of {len(ids)}. Against it: {r['against']}", "cites": moved or ids[:1]}
    if topic in ("other", "against", "check"):
        return {"text": r[topic], "cites": []}
    if topic == "wait":
        return {"text": r["if_wait"], "cites": []}
    return {"text": "This record does not answer that. Ask why, how sure, what else it could be, what is missing, what happens if you wait, or how to check.", "cites": []}


class Session:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.reset()

    def reset(self):
        self.decisions, self.opened, self.seen = {}, {}, {}

    def look(self, rid):
        rec(rid)
        self.seen.setdefault(rid, self.clock())

    def open_evidence(self, rid, sid):
        if sid not in [s["id"] for s in rec(rid)["signals"]]:
            raise Refused("No evidence with that number.", "evidence", 404)
        self.look(rid)
        self.opened.setdefault(rid, set()).add(sid)

    def decide(self, rid, body):
        r = rec(rid)
        if rid in self.decisions:
            raise Refused("Already decided. Reopen it to decide again.", "decision", 409)
        kind, reason, note, action = (text(body, k) for k in ("decision", "reason", "note", "action"))
        if kind not in ("accept", "change", "reject"):
            raise Refused("Choose accept, change or reject.", "decision")
        if kind == "accept" and r["confidence"] < CHECK_BELOW and not self.opened.get(rid):
            raise Refused(f"Confidence is under {CHECK_BELOW}. Open at least one piece of evidence before accepting.", "evidence")
        if kind == "change" and (len(action) < 8 or action == r["action"]):
            raise Refused("Write the action you want instead (8 characters or more, different from the agent's).", "action")
        if kind == "reject" and reason not in REASONS:
            raise Refused("Pick why you reject it.", "reason")
        if kind == "reject" and reason == "Other" and not note:
            raise Refused("Say what the other reason is.", "note")
        self.look(rid)
        d = {
            "id": rid, "asset": r["asset"], "decision": kind, "reason": reason if kind == "reject" else "",
            "note": note, "action": action if kind == "change" else r["action"] if kind == "accept" else "",
            "opened": len(self.opened.get(rid, ())), "of": len(r["signals"]), "seconds": int(self.clock() - self.seen[rid]),
        }
        self.decisions[rid] = d
        return d

    def reopen(self, rid):
        rec(rid)
        self.decisions.pop(rid, None)
        self.seen.pop(rid, None)

    def state(self):
        log = list(self.decisions.values())
        summary = {k: sum(d["decision"] == k for d in log) for k in ("accept", "change", "reject")}
        summary["waiting"] = len(RECS) - len(log)
        summary["unread"] = sum(d["opened"] == 0 for d in log)
        return {
            "recs": RECS, "reasons": REASONS, "check_below": CHECK_BELOW, "log": log, "summary": summary,
            "opened": {k: sorted(v) for k, v in self.opened.items()},
        }
