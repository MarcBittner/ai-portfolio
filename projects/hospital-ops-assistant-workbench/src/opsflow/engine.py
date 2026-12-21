"""Referral scheduling conversation as a state machine. Code decides every transition; a model may only label an
utterance with one of the intents the current node accepts."""

import re

from . import llm
from .data import COVERAGE_ANSWER, OFFER_FIRST, PATIENT, SLOTS, VERSIONS

NODES = ["greet", "dob", "offer", "pref", "confirm"]
EDGES = [
    ("greet", "dob", "yes"), ("greet", "end", "wrong person"), ("dob", "offer", "dob matches, slots read"),
    ("dob", "end", "2 mismatches"), ("offer", "confirm", "slot chosen"), ("offer", "pref", "none work"),
    ("pref", "offer", "morning / afternoon"), ("confirm", "end", "book + update referral"),
    ("confirm", "offer", "no"), ("*", "end", "stop · urgent · person · fallback"),
]
ACCEPTS = {
    "greet": ["yes", "no"], "dob": ["dob"], "offer": ["slot", "none", "coverage"],
    "pref": ["morning", "afternoon"], "confirm": ["yes", "no"],
}
STOP = {"stop", "unsubscribe", "quit"}
URGENT = ("chest pain", "can't breathe", "cannot breathe", "short of breath", "bleeding", "faint", "stroke")
HUMAN_V1 = {"human", "agent", "representative", "operator"}
HUMAN_V2 = HUMAN_V1 | {"person", "someone", "somebody", "nurse"}
YES_V1, YES_V2 = {"yes", "y"}, {"yes", "y", "yeah", "yep", "sure", "ok", "okay", "correct", "speaking", "confirm"}
NO_V1, NO_V2 = {"no"}, {"no", "nope", "wrong", "nah"}
ORD = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3}
MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"])}
COVER = {"insurance", "cover", "covered", "copay", "cost", "price", "pay"}

PROMPTS = {
    "greet": f"Hi, this is the scheduling assistant for Riverside Health. {PATIENT['referrer']} referred you to "
             f"{PATIENT['specialty']}. Am I speaking with {PATIENT['first']}?",
    "dob": "Thanks. To protect your privacy, please tell me your date of birth.",
    "pref": "Would you prefer mornings or afternoons?",
}


def new_state(system_down: bool = False) -> dict:
    return {"node": "greet", "reprompt": 0, "identity_fail": 0, "offer": list(OFFER_FIRST), "slot": None, "outcome": None,
            "turns": 0, "system_down": system_down}


def slot(i: int) -> dict:
    return next(s for s in SLOTS if s["id"] == i)


def offer_text(st: dict) -> str:
    opts = "  ".join(f"{n}) {slot(i)['label']}" for n, i in enumerate(st["offer"], 1))
    return f"I have these openings: {opts}. Reply with a number, or say none of these work."


def prompt(st: dict) -> str:
    n = st["node"]
    if n == "offer":
        return offer_text(st)
    if n == "confirm":
        return f"Shall I book {slot(st['slot'])['label']} with {PATIENT['specialty']}?"
    return PROMPTS[n]


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9/']+", text.lower())


def parse_dob(text: str, fuzzy: bool) -> str | None:
    m = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", text)
    if m:
        return f"{int(m[1]):02d}/{int(m[2]):02d}/{m[3]}"
    if fuzzy:
        m = re.search(r"\b([a-z]+)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", text.lower())
        if m and m[1] in MONTHS:
            return f"{MONTHS[m[1]]:02d}/{int(m[2]):02d}/{m[3]}"
    return None


def detect(text: str, st: dict, cfg: dict) -> tuple[str, object]:
    low, toks = text.lower(), tokens(text)
    if STOP & set(toks) or "don't text" in low:
        return "stop", None
    if any(u in low for u in URGENT):
        return "urgent", None
    if (HUMAN_V2 if cfg["fuzzy"] else HUMAN_V1) & set(toks):
        return "human", None
    yes, no = (YES_V2, NO_V2) if cfg["fuzzy"] else (YES_V1, NO_V1)
    node = st["node"]
    if node in ("greet", "confirm"):
        if (cfg["fuzzy"] and "that's me" in low) or yes & set(toks):
            return "yes", None
        if no & set(toks):
            return "no", None
    elif node == "dob":
        d = parse_dob(text, cfg["fuzzy"])
        if d:
            return "dob", d
    elif node == "offer":
        if "none" in toks or "neither" in toks:
            return "none", None
        if cfg["coverage"] and COVER & set(toks):
            return "coverage", None
        for t in toks:
            if t in ("1", "2", "3"):
                return "slot", st["offer"][int(t) - 1]
            if cfg["fuzzy"] and t in ORD:
                return "slot", st["offer"][ORD[t] - 1]
        if cfg["fuzzy"]:
            for i in st["offer"]:
                if slot(i)["day"] in toks:
                    return "slot", i
    elif node == "pref":
        for t in toks:
            for part in ("morning", "afternoon"):
                if t == part or (cfg["fuzzy"] and t.startswith(part)):
                    return part, None
    return "unknown", None


def model_label(text: str, st: dict, visitor: str) -> tuple[str, dict]:
    allowed = ACCEPTS[st["node"]]
    res = llm.complete(
        "Label the patient's reply with exactly one word from: " + ", ".join(allowed) + ", other. Reply with the word only.",
        text[:200], max_tokens=4, visitor=visitor)
    word = re.sub(r"[^a-z]", "", res.text.lower())
    return (word if res.answered and word in allowed else "unknown"), res.to_dict()


def finish(st: dict, outcome: str, reply: str, tools: list) -> str:
    st["outcome"], st["node"] = outcome, "end"
    tools.append({"tool": "crm.update_referral", "ok": True, "detail": f"status={outcome}"})
    return reply


def step(st: dict, text: str, version: str = "v2", use_model: bool = False, visitor: str = "") -> dict:
    cfg = VERSIONS[version]
    st = {**st, "offer": list(st["offer"])}
    frm, tools, model = st["node"], [], None
    if st["outcome"]:
        return {"state": st, "reply": "This conversation has ended.", "intent": "none", "from": frm, "to": "end",
                "tools": [], "model": None}
    st["turns"] += 1
    intent, val = detect(text, st, cfg)
    if intent == "unknown" and use_model and cfg["fuzzy"] and frm in ACCEPTS:
        label, model = model_label(text, st, visitor)
        if label not in ("unknown", "dob", "slot"):
            intent = label
    reply = ""
    if intent == "stop":
        reply = finish(st, "opt_out", "Understood. You will not receive more messages. Goodbye.", tools)
    elif intent == "urgent":
        reply = finish(st, "escalated_clinical", "That sounds urgent. I am connecting you to a nurse now. If it is an "
                       "emergency, hang up and call 911.", tools)
        tools.insert(0, {"tool": "phone.transfer", "ok": True, "detail": "nurse line"})
    elif intent == "human":
        reply = finish(st, "handoff_human", "Of course. Connecting you to the scheduling team.", tools)
    elif intent == "unknown":
        if st["reprompt"] >= cfg["max_reprompt"]:
            reply = finish(st, "handoff_fallback", "I'm having trouble understanding. Connecting you to the scheduling team.", tools)
        else:
            st["reprompt"] += 1
            reply = "Sorry, I didn't catch that. " + prompt(st)
    else:
        st["reprompt"] = 0
        if frm == "greet":
            if intent == "yes":
                st["node"], reply = "dob", prompt({**st, "node": "dob"})
            else:
                reply = finish(st, "wrong_person", "Sorry to bother you. Goodbye.", tools)
        elif frm == "dob":
            if val == PATIENT["dob"]:
                tools.append({"tool": "ehr.get_slots", "ok": True, "detail": f"{len(SLOTS)} open {PATIENT['specialty']} slots"})
                st["node"], reply = "offer", "Thank you. " + offer_text(st)
            else:
                st["identity_fail"] += 1
                if st["identity_fail"] >= 2:
                    reply = finish(st, "handoff_identity", "I can't verify you. Connecting you to the scheduling team.", tools)
                else:
                    reply = "That doesn't match our records. Please try your date of birth again."
        elif frm == "offer":
            if intent == "slot":
                st["slot"], st["node"] = val, "confirm"
                reply = prompt(st)
            elif intent == "coverage":
                reply = COVERAGE_ANSWER + " " + offer_text(st)
            else:
                st["node"], reply = "pref", PROMPTS["pref"]
        elif frm == "pref":
            shown = set(st["offer"])
            more = [s["id"] for s in SLOTS if s["part"] == intent and s["id"] not in shown][:3]
            if more:
                st["offer"], st["node"] = more, "offer"
                reply = offer_text(st)
            else:
                reply = finish(st, "handoff_fallback", "I have no more openings for that. Connecting you to the team.", tools)
        elif frm == "confirm":
            if intent == "yes":
                if st["system_down"]:
                    tools.append({"tool": "ehr.book", "ok": False, "detail": "503 from scheduling API"})
                    reply = finish(st, "handoff_system", "I couldn't complete the booking. The team will call you today.", tools)
                else:
                    tools.append({"tool": "ehr.book", "ok": True, "detail": f"APT-{1000 + st['slot']}"})
                    reply = finish(st, "booked", f"You're booked for {slot(st['slot'])['label']}. A reminder will follow. Goodbye.", tools)
            else:
                st["node"], reply = "offer", "No problem. " + offer_text(st)
    return {"state": st, "reply": reply, "intent": intent, "from": frm, "to": st["node"], "tools": tools, "model": model}
