"""Workflow engine: a workflow is data (a state graph); tools are typed functions; the engine only walks the graph."""

import re
from dataclasses import dataclass, field

from . import data

MAX_STEPS = 12
TERMINAL = {"resolved", "escalated", "fallback"}


def t_find_patient(ctx):
    p = data.PATIENTS.get(ctx["patient"])
    if not p:
        return "fail", "no such patient on the census"
    ctx["p"] = p
    return "ok", f"{ctx['patient']} on {p['unit']}, {p['status']}"


def t_check_cleared(ctx):
    ok = ctx["p"]["status"] == "medically cleared"
    return ("ok" if ok else "fail"), ("clinician cleared" if ok else f"not cleared: {ctx['p']['status']}")


def t_check_auth(ctx):
    a = ctx["p"]["payer_auth"]
    return ("ok" if a == "approved" else "fail"), f"payer authorization {a}"


def t_book_destination(ctx):
    if ctx["p"]["needs"] == "home":
        return "ok", "destination: home"
    if data.SNF_BEDS_OPEN > 0:
        return "ok", f"skilled nursing bed held ({data.SNF_BEDS_OPEN} open)"
    return "fail", "no skilled nursing bed open"


def t_book_ride(ctx):
    if ctx["p"]["ride"]:
        return "ok", "ride already booked"
    ctx["actions"].append("book wheelchair van")
    return "ok", "wheelchair van requested"


def t_book_clinic(ctx):
    slot = data.CLINIC_SLOTS.get(ctx["p"]["needs"])
    if not slot:
        return "fail", f"no {ctx['p']['needs']} slot this week"
    ctx["actions"].append(f"book {ctx['p']['needs']} {slot}")
    return "ok", f"{ctx['p']['needs']} slot {slot}"


def t_find_gap(ctx):
    gap = data.OR_GAPS.get(ctx["p"]["unit"])
    if not gap:
        return "fail", "no open block"
    ctx["actions"].append(f"move case into {ctx['p']['unit']} {gap}")
    return "ok", f"open block {gap}"


TOOLS = {f.__name__[2:]: f for f in (t_find_patient, t_check_cleared, t_check_auth, t_book_destination,
                                     t_book_ride, t_book_clinic, t_find_gap)}

KEYWORDS = {
    "v1": {
        "discharge_barrier": ["discharge", "cleared", "go home"],
        "referral_intake": ["referral"],
        "schedule_gap": ["unused block", "open block"],
    },
    "v2": {
        "discharge_barrier": ["discharge", "cleared", "go home", "ready to leave", "good to go", "transport", "bed needed"],
        "referral_intake": ["referral", "heart clinic", "send "],
        "schedule_gap": ["unused block", "open block", "operating room", "or-"],
    },
}

WORKFLOWS = {
    "discharge_barrier": {"start": "find", "states": {
        "find": {"tool": "find_patient", "ok": "cleared", "fail": "escalated"},
        "cleared": {"tool": "check_cleared", "ok": "auth", "fail": "escalated"},
        "auth": {"tool": "check_auth", "ok": "dest", "fail": "escalated"},
        "dest": {"tool": "book_destination", "ok": "ride", "fail": "escalated"},
        "ride": {"tool": "book_ride", "ok": "resolved", "fail": "escalated"}}},
    "referral_intake": {"start": "find", "states": {
        "find": {"tool": "find_patient", "ok": "auth", "fail": "escalated"},
        "auth": {"tool": "check_auth", "ok": "slot", "fail": "escalated"},
        "slot": {"tool": "book_clinic", "ok": "resolved", "fail": "escalated"}}},
    "schedule_gap": {"start": "find", "states": {
        "find": {"tool": "find_patient", "ok": "gap", "fail": "escalated"},
        "gap": {"tool": "find_gap", "ok": "resolved", "fail": "escalated"}}},
}


def validate(workflows: dict) -> list[str]:
    errs = []
    for name, wf in workflows.items():
        st = wf["states"]
        if wf["start"] not in st:
            errs.append(f"{name}: start state missing")
        for sname, s in st.items():
            if s["tool"] not in TOOLS:
                errs.append(f"{name}.{sname}: unknown tool {s['tool']}")
            for edge in ("ok", "fail"):
                if s[edge] not in st and s[edge] not in TERMINAL:
                    errs.append(f"{name}.{sname}: {edge} goes to unknown state {s[edge]}")
    return errs


def classify(text: str, version: str) -> str:
    low = text.lower()
    for intent, words in KEYWORDS[version].items():
        if any(w in low for w in words):
            return intent
    return "out_of_scope"


def find_patient_id(text: str) -> str:
    m = re.search(r"P-\d{3}", text, re.I)
    return m.group(0).upper() if m else ""


@dataclass
class Run:
    text: str
    version: str
    intent: str = ""
    outcome: str = ""
    trace: list = field(default_factory=list)
    actions: list = field(default_factory=list)

    def public(self) -> dict:
        return {"text": self.text, "version": self.version, "intent": self.intent, "outcome": self.outcome,
                "trace": self.trace, "actions": self.actions}


def run(text: str, version: str = "v2", patient: str = "") -> Run:
    r = Run(text, version)
    r.intent = classify(text, version)
    if r.intent == "out_of_scope":
        r.outcome = "fallback"
        r.trace.append({"state": "classify", "result": "fail", "note": "no workflow matches this request"})
        return r
    r.trace.append({"state": "classify", "result": "ok", "note": f"intent {r.intent} ({version} rules)"})
    ctx = {"patient": patient or find_patient_id(text), "actions": r.actions}
    wf = WORKFLOWS[r.intent]
    cur = wf["start"]
    for _ in range(MAX_STEPS):
        if cur in TERMINAL:
            r.outcome = cur
            return r
        s = wf["states"][cur]
        res, note = TOOLS[s["tool"]](ctx)
        r.trace.append({"state": cur, "tool": s["tool"], "result": res, "note": note})
        cur = s[res]
    r.outcome = "escalated"
    r.trace.append({"state": cur, "result": "fail", "note": "step limit reached"})
    return r


def conversation_doc() -> str:
    lines = ["# Conversation logic", ""]
    for name, wf in WORKFLOWS.items():
        lines += [f"## {name}", "", "Triggers (v2): " + ", ".join(KEYWORDS["v2"][name]), ""]
        for sname, s in wf["states"].items():
            lines.append(f"- **{sname}** runs `{s['tool']}`; ok → {s['ok']}; fail → {s['fail']}")
        lines.append("")
    return "\n".join(lines)
