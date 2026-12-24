"""The rules for sending money when the provider may not answer.

A transfer is 'ready', 'sending', 'unknown', 'paid' or 'declined'. Only 'ready' can be sent.
"""

from datetime import UTC, datetime, timedelta

from . import db, provider

# "No record" straight after sending may only mean the request is still on its way.
GRACE = timedelta(minutes=10)


class Refused(Exception):
    pass


class NoAnswer(Exception):
    pass


class NotFound(Exception):
    pass


def money(amount: int) -> str:
    return f"KES {amount:,}"


def _get(c, transfer_id: int) -> dict:
    t = c.execute("SELECT * FROM transfers WHERE id = %s", (transfer_id,)).fetchone()
    if not t:
        raise NotFound("No such transfer.")
    return t


def _move(t: dict, state: str, note: str, allowed: tuple[str, ...] = ("sending",)) -> bool:
    """Change state only if nobody else has changed it meanwhile."""
    with db.connect() as c:
        changed = c.execute("UPDATE transfers SET state = %s WHERE id = %s AND reference = %s AND state = ANY(%s)",
                            (state, t["id"], t["reference"], list(allowed))).rowcount
        if changed:
            c.execute("INSERT INTO events (transfer_id, text) VALUES (%s, %s)", (t["id"], note))
    return bool(changed)


def _why_not(t: dict) -> str:
    who, ref = t["household"], t["reference"]
    return {
        "unknown": f"Not sent. {who} got no answer, so {money(t['amount'])} may already have left "
                   f"(reference {ref}). Check with the provider first.",
        "sending": f"Not sent. A request for {who} is already on its way (reference {ref}).",
        "paid": f"Not sent. {who} has already been paid (reference {ref}).",
        "declined": f"Not sent. The provider declined {who}. Correct the number first.",
    }.get(t["state"], f"Not sent. {who} changed while you were looking. Try again.")


def send(transfer_id: int, deliver=None) -> str:
    """Send one 'ready' transfer. Returns 'paid' or 'declined'."""
    # The claim is committed before the provider is called, so a crash leaves a trace to check.
    with db.connect() as c:
        t = c.execute("UPDATE transfers SET state = 'sending', attempts = attempts + 1, sent_at = now() "
                      "WHERE id = %s AND state = 'ready' RETURNING *", (transfer_id,)).fetchone()
        if not t:
            raise Refused(_why_not(_get(c, transfer_id)))
    who, ref = t["household"], t["reference"]
    if t["attempts"] > 1:
        _ask_about_earlier_requests(t)
    try:
        (deliver or provider.send)(ref, t["phone"], t["amount"])
    except provider.Timeout:
        _move(t, "unknown", f"Sent {ref}. No answer from the provider.")
        raise NoAnswer(f"The provider did not answer for {who}. It is now locked until checked.") from None
    except provider.Declined as e:
        _move(t, "declined", f"Declined: {e}.")
        return "declined"
    _move(t, "paid", f"Provider confirmed {ref}.")
    return "paid"


def _ask_about_earlier_requests(t: dict) -> None:
    """A request that had vanished or been declined can still be paid late."""
    before = t["state"]
    for reference in [*t["old_references"], t["reference"]]:
        try:
            answer = provider.status(reference)
        except provider.Timeout:
            _move(t, "declined" if before == "declined" else "ready",
                  "Not sent again: the provider status service did not answer.", (before,))
            raise NoAnswer("Not sent. The provider status service did not answer, so nothing changed.") from None
        if answer == "completed":
            _move(t, "paid", f"Found paid under {reference} just before resending.", (before,))
            raise Refused(f"Not sent. {t['household']} was already paid: an earlier request was paid late.")
        if answer == "processing":
            _move(t, "unknown", "The provider is still processing an earlier request.", (before,))
            raise Refused(f"Not sent. The provider is still processing an earlier request for {t['household']}.")


def check() -> dict:
    """Ask the provider about every transfer that has no answer."""
    with db.connect() as c:
        waiting = c.execute("SELECT * FROM transfers WHERE state = 'unknown' OR (state = 'sending' AND sent_at < %s) "
                            "ORDER BY id", (datetime.now(UTC) - GRACE,)).fetchall()
    if not waiting:
        raise Refused("Nothing is waiting for an answer.")
    report = dict.fromkeys(["was_paid", "never_arrived", "still_open", "declined", "no_reply"], 0)
    in_flight = []
    open_states = ("unknown", "sending")
    for t in waiting:
        try:
            answer = provider.status(t["reference"])
        except provider.Timeout:
            report["no_reply"] += 1
            continue
        if answer == "completed":
            report["was_paid"] += _move(t, "paid", "Checked: it had been paid. Not sent again.", open_states)
            in_flight.append(t["amount"])
        elif answer == "failed":
            report["declined"] += _move(t, "declined", "Checked: the provider had declined it.", open_states)
        elif answer == "not_found" and datetime.now(UTC) - t["sent_at"] >= GRACE:
            report["never_arrived"] += _move(
                t, "ready", "Checked: the provider never received it. Safe to send with the same reference.",
                open_states)
        else:
            if answer == "processing":
                in_flight.append(t["amount"])
                note = "Checked: the provider is still processing it. Stays locked."
            else:
                note = "Checked: no record yet, too soon to trust that. Stays locked."
            report["still_open"] += _move(t, "unknown", note, open_states)
    if report["no_reply"] == len(waiting):
        raise NoAnswer("The provider status service did not answer. Nothing changed. Try again shortly.")
    return {"checked": len(waiting), **report,
            "blind_retry_double_households": len(in_flight), "blind_retry_double_amount": sum(in_flight)}


def match() -> dict:
    """Compare the provider's statement with our ledger, and close what it proves was paid."""
    try:
        lines = provider.statement()
    except provider.Timeout:
        raise NoAnswer("The provider statement did not arrive. Nothing changed.") from None
    with db.connect() as c:
        ours = {ref: t for t in c.execute("SELECT * FROM transfers ORDER BY id")
                for ref in [*t["old_references"], t["reference"]]}
    seen: dict[str, int] = {}
    problems = []
    closed = 0
    for line in lines:
        t = ours.get(line["reference"])
        if not t:
            problems.append(f"{money(line['amount'])} left under {line['reference']}, which is not in our ledger.")
            continue
        if line["reference"] in t["old_references"]:
            problems.append(f"{line['reference']} was paid after the provider had declined it.")
        elif line["amount"] != t["amount"] or line["phone"] != t["phone"]:
            problems.append(f"{t['reference']}: the amount or number on the statement differs from ours.")
        seen[t["household"]] = seen.get(t["household"], 0) + 1
        if seen[t["household"]] == 1 and t["state"] != "paid":
            closed += _move(t, "paid", "Found on the provider statement.", ("ready", "sending", "unknown", "declined"))
    with db.connect() as c:
        paid = c.execute("SELECT household FROM transfers WHERE state = 'paid' ORDER BY id").fetchall()
    problems += [f"{t['household']} is marked paid but is not on the statement."
                 for t in paid if t["household"] not in seen]
    return {"provider_payments": len(lines), "paid_here": len(paid), "closed_now": closed,
            "paid_twice": [household for household, n in seen.items() if n > 1], "problems": problems}


def correct_number(transfer_id: int, phone: str) -> str:
    """A declined transfer moved no money, so it may go to a new number under a new reference."""
    with db.connect() as c:
        t = _get(c, transfer_id)
        if t["state"] != "declined":
            raise Refused(f"The number for {t['household']} can only change after the provider declines it.")
        other = c.execute("SELECT household FROM transfers WHERE phone = %s AND id <> %s", (phone, t["id"])).fetchone()
        if other:
            raise Refused(f"That number belongs to {other['household']}. Their money would go to the wrong household.")
    _ask_about_earlier_requests(t)
    revision = t["revision"] + 1
    suffix = chr(ord("A") + revision - 1) if revision <= 26 else f"R{revision}"
    reference = f"{t['reference'].rsplit('-', 1)[0]}-{suffix}"
    with db.connect() as c:
        changed = c.execute("UPDATE transfers SET phone = %s, revision = %s, reference = %s, state = 'ready', "
                            "old_references = old_references || reference, attempts = 0 "
                            "WHERE id = %s AND revision = %s AND state = 'declined'",
                            (phone, revision, reference, t["id"], t["revision"])).rowcount
        if not changed:
            raise Refused(f"{t['household']} changed while you were looking. Try again.")
        c.execute("INSERT INTO events (transfer_id, text) VALUES (%s, %s)",
                  (t["id"], f"Number corrected. New reference {reference}."))
    return send(transfer_id)


def snapshot() -> dict:
    with db.connect() as c:
        transfers = c.execute(
            "SELECT t.id, t.household, t.phone, t.amount, t.state, t.reference, t.attempts, t.field_note, "
            "(SELECT text FROM events e WHERE e.transfer_id = t.id ORDER BY e.id DESC LIMIT 1) AS note "
            "FROM transfers t ORDER BY t.id").fetchall()
        log = c.execute("SELECT e.at, t.household, e.text FROM events e JOIN transfers t ON t.id = e.transfer_id "
                        "ORDER BY e.id DESC LIMIT 40").fetchall()
    totals = {s: {"count": 0, "amount": 0} for s in ("paid", "unknown", "declined", "ready")}
    for t in transfers:
        bucket = totals["unknown" if t["state"] == "sending" else t["state"]]
        bucket["count"] += 1
        bucket["amount"] += t["amount"]
    return {"transfers": transfers, "totals": totals, "log": log}
