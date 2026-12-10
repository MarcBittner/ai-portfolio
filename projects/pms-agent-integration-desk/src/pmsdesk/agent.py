"""One guest message in, a trace, the PMS state and a reply (or a handoff) out."""

from __future__ import annotations

from . import knowledge, reader
from .pms import VENDORS
from .tools import Runner

DEFAULTS = {"latest_auto_hour": 14, "max_auto_fee": 40}


def handle(message: str, vendor: str = "harborstay", fault: str = "none", safe: bool = True,
           use_model: bool = False, controls: dict | None = None, ask=reader.ask_gateway) -> dict:
    rules = {**DEFAULTS, **(controls or {})}
    pms = VENDORS[vendor](fault)
    run = Runner(pms, safe=safe)
    before = pms.booking()
    run.log("read", f"loaded booking {before['id']} from {pms.name}: {before['guest']}, {before['property']}, "
                    f"checkout {before['checkout_hour']}:00")
    understood = reader.read(message, use_model, ask)
    run.log("read", f"intent {understood['intent']} by {understood['source']}"
                    + (f", from the words \"{understood['evidence']}\"" if understood["evidence"] else ""))
    if understood["note"]:
        run.log("check", understood["note"])

    ignored: list = []
    used = None
    status, reply, reason = "escalated", "", ""
    first = before["guest"].split()[0]
    intent = understood["intent"]

    if intent == "late_checkout":
        hour = reader.requested_hour(message)
        used, ignored = knowledge.late_fee(before["property"])
        fee = used["late_fee"]
        run.log("read", f"policy {used['id']} chosen: ${fee}; {len(ignored)} conflicting note(s) ignored")
        if hour is None or hour <= before["checkout_hour"]:
            status, reason = "asked", "no later time in the message"
            reply = f"Hi {first}, what time would you like to check out?"
        elif hour > rules["latest_auto_hour"]:
            reason = f"{hour}:00 is later than the {rules['latest_auto_hour']}:00 your team lets the agent approve"
        elif fee > rules["max_auto_fee"]:
            reason = f"the ${fee} fee is above the ${rules['max_auto_fee']} limit for the agent"
        else:
            moved = run.run("move checkout", lambda k: pms.set_checkout(hour, k),
                            lambda b: b["checkout_hour"] == hour)
            charged = moved and run.run("add late fee", lambda k: pms.add_charge(fee, k),
                                        lambda b: b["charges"] == [float(fee)])
            if charged:
                status = "done"
                reply = f"Hi {first}, you're set: checkout is now {hour}:00. A ${fee} late fee is on your bill."
            else:
                reason = ("checkout moved but the fee could not be confirmed" if moved
                          else f"{pms.name} did not accept the change")
    elif intent == "maintenance":
        note = message.strip()[:120]
        if run.run("dispatch maintenance", lambda k: pms.open_ticket(note, k), lambda b: b["tickets"] == [note]):
            status = "done"
            reply = f"Hi {first}, sorry about that. I've opened a maintenance job and the team can see it now."
        else:
            reason = f"{pms.name} did not accept the maintenance job"
    elif intent == "money":
        reason = "refunds and discounts are always decided by a person"
    else:
        reason = "the agent has no tool for this"

    if status == "escalated":
        reply = f"Hi {first}, I've passed this to our team and a person will confirm. Nothing is final yet."
        run.log("skip", f"handed to a person: {reason}")
    try:
        pms.fault = "none"  # the page shows the true PMS state, past the outage
        after = pms.booking()
    finally:
        pms.fault = fault
    return {"status": status, "reason": reason, "reply": reply, "intent": intent, "source": understood["source"],
            "trace": run.trace, "policy": used, "ignored": ignored, "before": before, "after": after}
