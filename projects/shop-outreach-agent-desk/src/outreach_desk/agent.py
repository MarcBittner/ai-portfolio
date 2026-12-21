import re

SLOTS = ["Tue 9:00", "Tue 13:00", "Wed 10:00", "Thu 15:00"]

HANDOFF = [
    (r"gas|smell|smoke|spark|flood|burst|carbon monoxide|no heat.*(baby|elder)", "Possible safety issue: a technician must call now.", "urgent"),
    (r"lawyer|sue|review|angry|furious|ridiculous|refund|overcharg|scam", "Customer is upset or disputing a charge: needs a person.", "upset"),
    (r"how much|price|quote|cost|discount", "Pricing questions are not answered by the agent: needs the office.", "pricing"),
]


def reply(text: str, state: dict | None = None) -> dict:
    state = dict(state or {})
    t = text.lower().strip()
    if re.search(r"\b(stop|unsubscribe|quit)\b", t):
        return _out("Understood. You will not get more texts from us.", "opt_out", state | {"stage": "closed", "opted_out": True}, None)
    for pat, why, kind in HANDOFF:
        if re.search(pat, t):
            return _out("I am getting a person from the team to call you. You will hear from them shortly.", f"handoff:{kind}", state | {"stage": "handed_off"}, why)
    if state.get("stage") == "offered":
        pick = _pick_slot(t)
        if pick:
            return _out(f"You are booked for {pick}. A reminder will go out the day before.", "book", state | {"stage": "booked", "slot": pick}, None)
        if re.search(r"\b(no|not now|later|nope)\b", t):
            return _out("No problem. We will check in again next season.", "decline", state | {"stage": "closed"}, None)
        n = state.get("misses", 0) + 1
        if n >= 2:
            return _out("I want to be sure I get this right, so a person will follow up.", "handoff:confused", state | {"stage": "handed_off", "misses": n}, "Agent could not understand two replies in a row.")
        return _out("Sorry, which of these works: " + ", ".join(SLOTS) + "?", "clarify", state | {"misses": n}, None)
    if re.search(r"\b(yes|yeah|sure|ok|okay|book|schedule|tune|appointment|come)\b", t):
        return _out("Great. I have openings " + ", ".join(SLOTS) + ". Which works?", "offer_slots", state | {"stage": "offered"}, None)
    if re.search(r"\b(no|not now|later|nope)\b", t):
        return _out("No problem. We will check in again next season.", "decline", state | {"stage": "closed"}, None)
    return _out("I can help book a visit. Would you like an appointment this week?", "clarify", state | {"stage": "asked"}, None)


def _pick_slot(t: str) -> str | None:
    m = re.fullmatch(r"\s*(?:option\s*|#)?([1-4])\s*", t)
    if m:
        return SLOTS[int(m.group(1)) - 1]
    days = [s for s in SLOTS if s.split()[0].lower() in t or {"Tue": "tuesday", "Wed": "wednesday", "Thu": "thursday"}[s.split()[0]] in t]
    if len(days) > 1:
        hours = {s: int(s.split()[1].split(":")[0]) for s in days}
        nums = {int(x) % 12 for x in re.findall(r"\d{1,2}", t)}
        days = [s for s in days if hours[s] % 12 in nums]
    return days[0] if len(days) == 1 else None


def _out(message, action, state, handoff_reason):
    return {"reply": message, "action": action, "state": state, "handoff": handoff_reason is not None, "handoff_reason": handoff_reason}
