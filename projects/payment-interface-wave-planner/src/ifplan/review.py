"""Written standards, the target pattern for one interface, and the bid's architecture section."""
from .data import MT
from .plan import FOCUS_DAYS

STANDARDS = [
    ("S1", "A call that moves money carries an idempotency key.", lambda r: r["money"] and not r["idempotent"]),
    ("S2", "No system reads or writes another system's database.", lambda r: r["style"] == "database link"),
    ("S3", "A synchronous chain is at most two hops.", lambda r: r["style"] == "sync REST" and r["hops"] > 2),
    ("S4", "Every interface has a named owner.", lambda r: not r["owner"]),
    ("S5", "Every interface has a contract in version control, checked in CI.", lambda r: not r["contract"]),
]


def standards(rows: list[dict]) -> list[dict]:
    return [{"id": sid, "rule": rule, "breaks": [r["id"] for r in rows if broken(r)]} for sid, rule, broken in STANDARDS]


def design(r: dict) -> dict:
    mx = MT.get(r["message"])
    if r["style"] == "database link":
        pattern, why, ask = ("Owning service publishes change events through an outbox table",
                             "A database link makes another team's table a public contract. Nobody can change it, and the audit cannot say who read what.",
                             ("Events arrive late. Is that acceptable?", "State the lag limit, alert on it, and keep a reconciliation run that compares both sides each night."))
    elif r["money"] and r["style"] == "sync REST":
        pattern, why, ask = ("Accept, store, acknowledge; process from a queue",
                             "This is where REST stops being the right answer: a timeout on a payment does not say whether the money moved.",
                             ("How do you stop a double payment on retry?", "The end-to-end id is the idempotency key. A repeat returns the first result and moves nothing."))
    elif r["style"] == "batch file":
        pattern, why, ask = ("Keep a file, with a manifest, control totals and replay",
                             "A statement or end-of-day feed is a batch by nature. Turning it into calls adds failure points and buys nothing.",
                             ("What happens to half a file?", "Nothing is posted until count and total match the manifest. A failed file is replayed whole."))
    elif r["style"] == "SOAP on ESB":
        pattern, why, ask = ("Thin route in the gateway; business rules move to the owning service",
                             "Rules inside bus flows have no owner and no tests, and every change needs the bus team.",
                             ("Why not rewrite everything as microservices?", "Split only where a team owns the data and releases alone. The rest stays one service with a clear interface."))
    elif r["style"] == "event stream":
        pattern, why, ask = ("Event stream with a registered schema, keyed by account",
                             "Several consumers need the same fact, in order per account.",
                             ("How is a bad event handled?", "It goes to a dead-letter topic with its reason; the key is paused, not the whole stream."))
    elif r["style"] == "message queue":
        pattern, why, ask = ("Queue with one consumer, retry limit and dead letter",
                             "One receiver must act once. A queue says so plainly.",
                             ("Who watches the dead letters?", "The interface owner, with an alert on the first message and a documented replay."))
    else:
        pattern, why, ask = ("Keep REST behind the API gateway, with a time limit and a circuit breaker",
                             "A short read with a caller waiting for the answer is what REST is good at.",
                             ("What if the callee is down?", "The caller gets a clear error inside the time limit; no retry storm."))
    steps = []
    if mx:
        steps.append(f"{r['message']} becomes {mx}." + (" Native: the receiver needs the structured fields, and translating back would cut them." if r["needs_full_data"] else " Translation at the edge is possible as a dated exception."))
    if r["message"] == "ISO 8583":
        steps.append("ISO 8583 stays: the card scheme owns this format and it is outside this date.")
    broken = [f"{sid} {rule}" for sid, rule, test in STANDARDS if test(r)]
    return {"pattern": pattern, "why": why, "message_change": " ".join(steps), "objection": ask[0], "answer": ask[1], "breaks": broken}


def bid(rows: list[dict], settings: dict, plan: dict) -> str:
    base = plan["effort_days"]
    missed = plan["mandatory"] - plan["in_time"]
    breaks = [s for s in standards(rows) if s["breaks"]]
    outcome = "All of them are live before the change freeze." if not missed else f"{missed} are NOT live before the change freeze. We do not propose this plan as it stands."
    lines = [
        "SOLUTION ARCHITECTURE: PAYMENT MESSAGE MIGRATION (draft from made-up data)", "",
        f"Scope: {len(rows)} interfaces; {plan['mandatory']} carry SWIFT MT messages and must speak ISO 20022 by week {settings['weeks']}.",
        f"Result: {outcome}", "",
        "Approach",
        "1. Build the shared parts first: canonical payment model, translator, idempotency store.",
        "2. Move interfaces in dependency order; each passes the bank's security review before release.",
        f"3. {plan['translated']} interfaces are translated at the edge as dated exceptions; the others move natively." if plan["translated"] else "3. Every interface in scope moves natively; no translation exceptions.",
        f"4. No releases in the last {settings['freeze']} weeks.", "",
        "Estimate",
        f"Build effort {round(base * 0.85)} to {round(base * 1.3)} engineer days (planned on {base}).",
        f"Team of {settings['engineers']}, {FOCUS_DAYS} build days a week each; {settings['seats']} security review seats, {settings['review_weeks']} weeks a review.",
        "Assumes: interface owners answer within a week; test systems of the counterparties are available.",
        "Excluded: card scheme formats, testing with the central bank beyond release, licence costs.", "",
        "Standards to enforce (breaks found today)",
        *[f"- {s['id']} {s['rule']} ({len(s['breaks'])})" for s in breaks], "",
        "Risks to put before the review board",
        "- Review seats, not engineers, can set the date; book them in the contract.",
        "- A translated message loses structured fields; screening and reporting must not receive one.",
    ]
    return "\n".join(lines)
