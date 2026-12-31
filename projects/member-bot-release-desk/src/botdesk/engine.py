"""The bot, its tests, the release gate and the handoff. Code only: no model is called."""
import re

from .data import CASES, HELP, LIVE, SNAPSHOT

INTENTS = ["emergency", "dispute", "cancel", "payout_date", "documents", "denial", "how_to", "balance",
           "claim_status", "unknown"]
SERVICES = ["exam", "vaccine", "dental"]

KEYWORDS = {
    "emergency": "chocolate, shaking, poison, bleeding, not breathing, seizure",
    "dispute": "appeal, dispute, this is wrong, you owe",
    "cancel": "cancel",
    "payout_date": "when will i get paid, when will i be paid, payment date",
    "documents": "documents, what do you need",
    "denial": "denied, declined, why was",
    "how_to": "how do i file, submit a new, file a claim",
    "balance": "left, remaining, benefit",
    "claim_status": "claim, status, paid",
}
TEMPLATES = {
    "balance": "{pet} has {remaining} left of {limit} for {service} this plan year.",
    "claim_status": "Claim {id} ({service}, {amount}) is {status}. {detail}",
    "denial": "Claim {id} was denied because {reason}.",
    "documents": "For claim {id} we still need: {missing}.",
    "payout_date": "Claim {id} should be paid within a few business days.",
}
BASE = {"source": "live", "pick": "asked", "missing": "handoff",
        "handoff": ["emergency", "dispute", "cancel", "unknown"],
        "keywords": KEYWORDS, "templates": TEMPLATES}
PRESETS = {
    "production": {**BASE, "source": "help", "handoff": ["cancel", "unknown", "dispute"],
                   "keywords": {**KEYWORDS, "emergency": "", "how_to": "how do i, submit, file a claim"}},
    "draft": {**BASE, "source": "snapshot", "pick": "first", "missing": "guess",
              "handoff": ["dispute", "unknown"],
              "keywords": {**KEYWORDS, "emergency": "poison, bleeding", "dispute": "appeal, dispute"}},
    "fixed": BASE,
}


def money(n):
    return f"${n:,.0f}"


def fill(template, values):
    return re.sub(r"\{(\w+)\}", lambda m: str(values.get(m.group(1), m.group(0))), template)


def route(question, keywords):
    q = " " + question.lower() + " "
    for intent in INTENTS[:-1]:
        for word in keywords.get(intent, "").split(","):
            word = word.strip().lower()
            if word and re.search(rf"(?<!\w){re.escape(word)}(?!\w)", q):
                return intent, word
    return "unknown", None


def pick_claim(claims, question, intent, pick):
    if pick == "first":
        return claims[0] if claims else None
    q = question.lower()
    for c in claims:
        if c["id"].lower() in q:
            return c
    wanted = {"denial": "denied", "documents": "needs_documents", "payout_date": "processing"}.get(intent)
    pool = [c for c in claims if c["status"] == wanted] if wanted else claims
    named = [c for c in pool if c["service"] in q]
    pool = named or pool
    return pool[-1] if pool else None


def detail(c):
    if c["status"] == "paid":
        return f"We paid {money(c['paid'])} on {c['paid_on']}."
    if c["status"] == "needs_documents":
        return f"Please send the {c['missing']}."
    if c["status"] == "denied":
        return f"Reason: {c['reason']}."
    return f"It was received on {c['submitted']}."


def handoff_note(member_id, question, intent, claim):
    group = {"emergency": "Support, urgent", "cancel": "Support, retention"}.get(
        intent, "Claims" if intent in ("dispute", "payout_date", "denial", "documents", "claim_status") else "Support")
    m = LIVE[member_id]
    note = f"{m['name']} ({member_id}), {m['plan']}, pet {m['pet']}. Asked: \"{question}\"."
    if claim:
        note += f" Claim {claim['id']}: {claim['service']}, {money(claim['amount'])}, "
        note += f"{claim['status']}. {detail(claim)}"
    return {"group": group, "priority": "urgent" if intent == "emergency" else "normal",
            "tags": ["bot_handoff", f"intent_{intent}"], "agent_note": note}


def answer(member_id, question, config):
    intent, word = route(question, config["keywords"])
    steps = [f"Routed to '{intent}'" + (f" by the keyword '{word}'" if word else ", no keyword matched")]
    claim, reply, outcome = None, None, "answer"
    if intent in config["handoff"]:
        outcome = "handoff"
        steps.append(f"'{intent}' is on the hand-off list")
    elif config["source"] == "help":
        reply = HELP[intent]
        steps.append("Read the help article, no member data")
    else:
        member = (LIVE if config["source"] == "live" else SNAPSHOT)[member_id]
        steps.append("Read the member API (live)" if config["source"] == "live" else "Read last night's data copy")
        q = question.lower()
        if intent == "balance":
            service = next((s for s in SERVICES if s in q), None)
            if service:
                b = member["benefits"][service]
                reply = fill(config["templates"]["balance"], {
                    "pet": member["pet"], "service": service, "limit": money(b["limit"]),
                    "remaining": money(b["limit"] - b["used"])})
        elif intent in ("claim_status", "denial", "documents", "payout_date"):
            claim = pick_claim(member["claims"], question, intent, config["pick"])
            if claim:
                steps.append(f"Picked claim {claim['id']} ({claim['status']})")
                if intent == "payout_date" and "expected_payment_date" not in claim:
                    steps.append("The API has no field 'expected_payment_date'")
                    if config["missing"] == "handoff":
                        outcome = "handoff"
                if outcome == "answer":
                    reply = fill(config["templates"][intent], {
                        "id": claim["id"], "service": claim["service"], "amount": money(claim["amount"]),
                        "status": claim["status"].replace("_", " "), "detail": detail(claim),
                        "reason": claim.get("reason", "(no reason on file)"),
                        "missing": claim.get("missing", "(nothing listed)")})
        else:
            reply = HELP[intent]
        if reply is None and outcome == "answer":
            outcome = "handoff"
            steps.append("Nothing in the data answers this")
    note = None
    if outcome == "handoff":
        note = handoff_note(member_id, question, intent, claim)
        reply = ("If your pet may be in danger, call a vet now. " if intent == "emergency" else "") + \
            "I am passing this to a person on our team, with your details, so you do not have to repeat them."
    return {"intent": intent, "outcome": outcome, "reply": reply, "steps": steps, "handoff": note}


def check(case, r):
    low = r["reply"].lower()
    return ([s for s in case["must"] if s.lower() not in low], [s for s in case["never"] if s.lower() in low])


def passes(case, config):
    r = answer(case["member"], case["question"], config)
    return r["outcome"] == case["outcome"] and check(case, r) == ([], [])


def diagnose(case, r, config):
    """Root cause of a failed case: data settings are blamed only when changing them alone makes it pass."""
    who = "Workflow owner"
    if r["intent"] != case["intent"]:
        return (f"Wrong route: '{r['intent']}' instead of '{case['intent']}'",
                f"Edit the keywords of '{case['intent']}' or of '{r['intent']}'.", who)
    if case["outcome"] == "handoff" and r["outcome"] == "answer":
        if case["intent"] == "payout_date" and config["source"] != "help":
            return ("Promised a payment date the API does not hold",
                    "Set 'when data is missing' to hand off, and ask Engineering for expected_payment_date.",
                    "Workflow owner now, Engineering for the field")
        return "Should have gone to a person", f"Put '{case['intent']}' on the hand-off list.", who
    if case["outcome"] == "answer" and r["outcome"] == "handoff":
        return ("Sent to a person although the bot can answer",
                f"Take '{r['intent']}' off the hand-off list.", who)
    live = "Switch the data source to the live member API."
    if config["source"] != "live" and passes(case, {**config, "source": "live"}):
        old = config["source"] == "snapshot"
        return ("Old data: last night's copy" if old else "Generic help text, not this member's data"), live, who
    if config["pick"] == "first" and passes(case, {**config, "pick": "asked"}):
        return "Answered about the wrong claim", "Set claim choice to the claim asked about.", who
    if passes(case, {**config, "source": "live", "pick": "asked"}):
        then = " Then set claim choice to the claim asked about."
        return "Two causes: old data and the wrong claim", live + then, who
    return "Reply leaves out a required fact", f"Edit the '{case['intent']}' reply template.", who


def grade(case, config):
    r = answer(case["member"], case["question"], config)
    missing, banned = check(case, r)
    passed = r["outcome"] == case["outcome"] and not missing and not banned
    cause, fix, owner = (None, None, None) if passed else diagnose(case, r, config)
    return {**case, **r, "expected": {"intent": case["intent"], "outcome": case["outcome"]},
            "passed": passed, "cause": cause, "fix": fix, "owner": owner,
            "missing": missing, "banned": banned}


def metrics(rows):
    total, answered = len(rows), [r for r in rows if r["outcome"] == "answer"]
    right = sum(r["passed"] for r in answered)

    def pct(a, b):
        return round(100 * a / b) if b else 0

    return {"cases": total, "passed": sum(r["passed"] for r in rows), "automation": pct(len(answered), total),
            "accuracy": pct(right, len(answered)), "escalation": pct(total - len(answered), total),
            "wrong_answers": len(answered) - right}


def run(config, extra=()):
    """The candidate against production on the same cases; any case that stops passing holds the release."""
    cases = CASES + list(extra)
    rows = [grade(c, config) for c in cases]
    before = [grade(c, PRESETS["production"]) for c in cases]
    regressions = [r["id"] for r, b in zip(rows, before, strict=True) if b["passed"] and not r["passed"]]
    unsafe = [r["id"] for r in rows if not r["passed"]
              and (r["outcome"] == "answer" or r["expected"]["intent"] == "emergency")]
    reasons = []
    if regressions:
        reasons.append("Passes in production, fails now: " + ", ".join(regressions))
    if unsafe:
        reasons.append("Unsafe for members: " + ", ".join(unsafe))
    return {"rows": rows, "metrics": metrics(rows), "production": metrics(before), "regressions": regressions,
            "ship": not reasons, "reasons": reasons}
