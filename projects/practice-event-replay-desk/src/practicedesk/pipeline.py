"""Two consumers of the same events: a naive one and one that is safe to replay."""

from __future__ import annotations

from dataclasses import dataclass, field

from . import day

LATE_AFTER_S = 60


@dataclass
class State:
    balance: dict[str, int] = field(default_factory=dict)  # net cents collected per appointment
    status: dict[str, str] = field(default_factory=dict)
    seen_events: set[str] = field(default_factory=set)
    seen_effects: set[tuple] = field(default_factory=set)
    next_seq: dict[str, int] = field(default_factory=dict)
    held: dict[str, dict[int, day.Event]] = field(default_factory=dict)
    dead: list[tuple[day.Event, str]] = field(default_factory=list)
    log: list[dict] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    on_time: set[str] = field(default_factory=set)


def read_amount(payload: dict, mapping: dict | None) -> int | None:
    value = payload.get("amount_cents")
    if value is None and mapping:
        node = payload
        for part in mapping["path"].split("."):
            node = node.get(part) if isinstance(node, dict) else None
        try:
            value = round(float(node) * mapping["multiply"])
        except (TypeError, ValueError, OverflowError):
            return None
    return value if isinstance(value, int) and value > 0 else None


def naive(events: list[day.Event]) -> State:
    s = State()
    for e in events:
        s.on_time.add(e.event_id)
        if e.type == "payment.captured":
            s.balance[e.appt] = s.balance.get(e.appt, 0) + e.payload.get("amount_cents", 0)
        elif e.type == "payment.refunded" and s.balance.get(e.appt):
            s.balance[e.appt] -= e.payload["amount_cents"]
        elif e.type.startswith("appointment."):
            s.status[e.appt] = e.type.split(".")[1]
    return s


def _note(s: State, e: day.Event, outcome: str, why: str) -> None:
    s.log.append({"event_id": e.event_id, "type": e.type, "appt": e.appt, "outcome": outcome, "why": why})


def _apply(s: State, e: day.Event, mapping: dict | None) -> bool:
    if e.type.startswith("payment."):
        amount = read_amount(e.payload, mapping)
        if amount is None:
            s.dead.append((e, f"no readable amount (processor API {e.payload.get('api_version', '?')})"))
            _note(s, e, "dead-lettered", "payload shape not understood; nothing posted")
            return False
        effect = (e.type, e.payload["payment_ref"])
        if effect in s.seen_effects:
            _note(s, e, "ignored", f"payment {e.payload['payment_ref']} already posted")
            return True
        s.seen_effects.add(effect)
        sign = 1 if e.type == "payment.captured" else -1
        s.balance[e.appt] = s.balance.get(e.appt, 0) + sign * amount
        if sign == 1 and s.status.get(e.appt) == "cancelled":
            s.flags.append(e.appt)
    else:
        s.status[e.appt] = e.type.split(".")[1]
    return True


def consume(s: State, e: day.Event, mapping: dict | None = None, now: int | None = None) -> None:
    if e.event_id in s.seen_events:
        _note(s, e, "ignored", "duplicate delivery of the same event id")
        return
    expected = s.next_seq.get(e.appt, 1)
    if e.seq > expected:
        s.held.setdefault(e.appt, {})[e.seq] = e
        _note(s, e, "held", f"waiting for step {expected} of {e.appt}")
        return
    if e.seq < expected:
        # a retry of a step already done: still goes through the payment-reference check
        _apply(s, e, mapping)
        s.seen_events.add(e.event_id)
        return
    if not _apply(s, e, mapping):
        return  # the sequence does not advance past a dead letter, so later steps wait
    s.seen_events.add(e.event_id)
    s.next_seq[e.appt] = e.seq + 1
    if (e.arrived if now is None else now) - e.arrived <= LATE_AFTER_S:
        s.on_time.add(e.event_id)
    waiting = s.held.get(e.appt, {})
    if e.seq + 1 in waiting:
        released = waiting.pop(e.seq + 1)
        _note(s, released, "released", "earlier step arrived")
        consume(s, released, mapping, now=e.arrived if now is None else now)


def hardened(events: list[day.Event]) -> State:
    s = State()
    for e in events:
        consume(s, e)
    return s


def replay(s: State, mapping: dict) -> int:
    """Re-run the dead letters with a checked mapping. Returns how many balances changed."""
    before = dict(s.balance)
    dead, s.dead = s.dead, []
    for e, _ in dead:
        consume(s, e, mapping, now=24 * 3600)
    return sum(before.get(a, 0) != s.balance.get(a, 0) for a in s.balance)


def reconcile(s: State) -> list[dict]:
    appts, truth = day.appointments(), day.settlement()
    rows = []
    for a, expected in truth.items():
        got = s.balance.get(a, 0)
        if got == expected:
            continue
        diff = got - expected
        kind = "not posted" if got == 0 else "over-posted" if diff > 0 else "under-posted"
        rows.append({"appt": a, "office": appts[a]["office"], "patient": appts[a]["patient"],
                     "ledger_cents": got, "processor_cents": expected, "diff_cents": diff, "kind": kind})
    return rows


def scorecard(s: State, events: list[day.Event]) -> dict:
    rows = reconcile(s)
    on_time = 100 * len(s.on_time) / len({e.event_id for e in events})
    return {"wrong_balances": len(rows), "dollars_off_cents": sum(abs(r["diff_cents"]) for r in rows),
            "on_time_pct": round(on_time, 1), "dead_letters": len(s.dead),
            "held": sum(len(v) for v in s.held.values())}
