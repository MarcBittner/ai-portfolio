"""Rules that turn logged activity into thread coverage, an evidence stage and next moves."""

from datetime import date

from .data import AS_OF, FUNCTIONS

FRESH_DAYS = 30

STAGES = [
    ("prospecting", "Prospecting"),
    ("discovery", "Discovery"),
    ("validation", "Technical validation"),
    ("business_case", "Business case"),
    ("commit", "Commit"),
]

SHOWS = {
    "pain": "A technical buyer described the problem",
    "success_criteria": "Success criteria agreed",
    "test_passed": "Test run met the criteria",
    "budget": "Budget owner confirmed",
    "security": "Security review passed",
    "paper": "Signature process known",
}

TECHNICAL = {"ai_eng", "ai_ops", "data_platform"}


def coverage(account, touches, as_of=AS_OF):
    people = {p["id"]: p for p in account["people"]}
    out = {}
    for key, label in FUNCTIONS.items():
        days = [date.fromisoformat(t["date"]) for t in touches if people[t["person"]]["function"] == key]
        last = max(days, default=None)
        if last is None:
            state = "missing"
        else:
            state = "engaged" if (as_of - last).days <= FRESH_DAYS else "stale"
        out[key] = {"label": label, "state": state, "last": last.isoformat() if last else None}
    return out


def _criteria(account, touches, cover):
    people = {p["id"]: p for p in account["people"]}
    shown = {s for t in touches for s in t["shows"]}
    engaged = {k for k, v in cover.items() if v["state"] == "engaged"}
    pain = any("pain" in t["shows"] and people[t["person"]]["function"] in TECHNICAL for t in touches)
    return {
        "discovery": [(SHOWS["pain"], pain)],
        "validation": [
            (SHOWS["success_criteria"], "success_criteria" in shown),
            (SHOWS["test_passed"], "test_passed" in shown),
            ("AI engineering or AI operations active in the last 30 days", bool(engaged & {"ai_eng", "ai_ops"})),
        ],
        "business_case": [
            (SHOWS["budget"], "budget" in shown),
            ("Executive sponsor active in the last 30 days", "exec" in engaged),
        ],
        "commit": [
            (SHOWS["security"], "security" in shown),
            (SHOWS["paper"], "paper" in shown),
            ("At least three of the four groups active", len(engaged) >= 3),
        ],
    }


def stage(account, touches, cover):
    reached = "prospecting"
    checks = _criteria(account, touches, cover)
    for key, _ in STAGES[1:]:
        if not all(ok for _, ok in checks[key]):
            break
        reached = key
    ladder = [
        {"key": key, "label": label, "criteria": [{"text": text, "met": ok} for text, ok in checks[key]]}
        for key, label in STAGES[1:]
    ]
    return reached, ladder


ASKS = {
    "ai_eng": "Could we spend 30 minutes on how you trace and evaluate it today?",
    "ai_ops": "How do you find out it went wrong, and who gets paged? I would like to compare notes.",
    "data_platform": "Which of those files feed a model, and can you tell me which ones hold personal data?",
    "exec": "If someone asked today for every AI system and its owner, how long would the answer take?",
}


def draft(account, person, signals):
    """A draft is written only when there is a dated signal to quote."""
    signal = max((s for s in signals if s["function"] == person["function"]), key=lambda s: s["date"], default=None)
    if signal is None:
        return None
    first = person["name"].split()[0]
    return {
        "cites": signal,
        "subject": f"{account['name']}: your {signal['source']} from {signal['date']}",
        "body": f"Hi {first},\n\nI saw this in your {signal['source']}: \"{signal['text']}\"\n\n"
                f"{ASKS[person['function']]}",
    }


def next_moves(account, cover):
    moves = []
    for person in account["people"]:
        state = cover[person["function"]]["state"]
        if state == "engaged":
            continue
        written = draft(account, person, account["signals"])
        moves.append({
            "person": person["name"], "title": person["title"], "group": FUNCTIONS[person["function"]],
            "state": state, "draft": written,
            "note": None if written else "No draft: nothing recent to quote for this group. Research first.",
        })
    return moves


def governance_questions(system):
    """Questions a technical buyer will raise, derived from what is missing on each AI system."""
    out = []

    def add(topic, gap, engineer, executive):
        out.append({"topic": topic, "gap": gap, "engineer": engineer, "executive": executive})

    if system["affects_people"] and not system["eval_set"]:
        add("Bias", "No test set, so nobody can say whether it treats groups differently.",
            "Which cases would you put in a test set, and how often would you run it?",
            "If a customer says it treated them unfairly, what would you show them?")
    if not system["decision_log"]:
        add("Auditability", "Decisions are not logged.",
            "Given one bad output from last week, can you rebuild the input, model version and prompt?",
            "How long would it take to answer a regulator about a single decision?")
    if not system["owner"]:
        add("Model risk", "No named owner.",
            "Who approves a model or prompt change before it ships?",
            "Who is accountable when this system is wrong?")
    if system["personal_data"]:
        add("Personal data", "Personal data reaches the model.",
            "Which source files hold it, and what strips it before the prompt?",
            "Can you list where that data ends up?")
    return out


def assess(account, extra=()):
    touches = sorted([*account["touches"], *extra], key=lambda t: t["date"])
    cover = coverage(account, touches)
    reached, ladder = stage(account, touches, cover)
    order = [k for k, _ in STAGES]
    labels = dict(STAGES)
    engaged = sum(v["state"] == "engaged" for v in cover.values())
    return {
        "id": account["id"], "name": account["name"], "industry": account["industry"], "amount": account["amount"],
        "rep_stage": account["rep_stage"], "rep_stage_label": labels[account["rep_stage"]],
        "evidence_stage": reached, "evidence_stage_label": labels[reached],
        "overstated": order.index(account["rep_stage"]) > order.index(reached),
        "single_threaded": engaged < 2, "engaged": engaged, "coverage": cover,
        "ladder": ladder, "moves": next_moves(account, cover), "touches": touches,
        "people": account["people"], "signals": account["signals"],
        "systems": [{**s, "questions": governance_questions(s)} for s in account["systems"]],
    }


def summary(deals):
    return {
        "rep_commit": sum(d["amount"] for d in deals if d["rep_stage"] == "commit"),
        "evidence_commit": sum(d["amount"] for d in deals if d["evidence_stage"] == "commit"),
        "overstated": sum(d["overstated"] for d in deals),
        "single_threaded": sum(d["single_threaded"] for d in deals),
        "open": sum(d["amount"] for d in deals),
    }


SOURCE_POINTS = {
    "incident note": 30, "press release": 20, "job post": 15, "engineering blog": 15,
    "earnings call": 15, "conference talk": 10,
}


def rank_prospects(prospects, as_of=AS_OF):
    ranked = []
    for account in prospects:
        parts = []
        for s in account["signals"]:
            age = (as_of - date.fromisoformat(s["date"])).days
            points = SOURCE_POINTS.get(s["source"], 5)
            if age > FRESH_DAYS:
                points //= 3
            parts.append({**s, "age": age, "points": points, "group": FUNCTIONS[s["function"]]})
        first = max(parts, key=lambda p: (p["points"], p["date"]))
        opener = {
            "to": first["group"],
            "body": f"I saw this in your {first['source']} on {first['date']}: \"{first['text']}\"\n\n"
                    f"{ASKS[first['function']]}",
        }
        ranked.append({"id": account["id"], "name": account["name"], "industry": account["industry"],
                       "score": sum(p["points"] for p in parts), "signals": parts, "opener": opener})
    return sorted(ranked, key=lambda a: -a["score"])
