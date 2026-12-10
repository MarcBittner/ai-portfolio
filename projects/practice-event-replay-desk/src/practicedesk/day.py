"""One synthetic morning of scheduling and payment events for a three-office dental group."""

from __future__ import annotations

from dataclasses import dataclass, field

OFFICES = ["Maple St", "Harbor Ave", "North Park"]
PATIENTS = ["R. Okafor", "J. Lind", "M. Petrov", "S. Alvarez", "D. Cho", "A. Haddad",
            "T. Nguyen", "K. Boyd", "L. Marino", "P. Shah", "E. Frost", "C. Imani"]
COPAYS = [4500, 12000, 3000, 8500, 6000, 15000, 2500, 9900, 7000, 5000, 11000, 4000]
NEW_SHAPE = {"A05", "A06", "A08", "A09"}  # sent by the processor's upgraded API
REFUNDED = {"A03": 3000, "A11": 2000}
CANCELLED_BUT_CHARGED = "A12"


@dataclass(frozen=True)
class Event:
    event_id: str
    type: str
    appt: str
    seq: int
    arrived: int  # seconds after 08:00
    payload: dict = field(default_factory=dict)


def appointments() -> dict[str, dict]:
    return {f"A{i + 1:02d}": {"patient": p, "office": OFFICES[i % 3], "copay_cents": COPAYS[i]}
            for i, p in enumerate(PATIENTS)}


def capture_payload(appt: str, cents: int) -> dict:
    ref = f"pay_{appt.lower()}"
    if appt in NEW_SHAPE:
        return {"payment_ref": ref, "api_version": "v2",
                "amount": {"minor_units": cents, "decimal": f"{cents / 100:.2f}", "currency": "USD"},
                "fee": {"minor_units": cents * 29 // 1000 + 30}}
    return {"payment_ref": ref, "api_version": "v1", "amount_cents": cents}


def events() -> list[Event]:
    appts = appointments()
    out: list[Event] = []
    t = 0

    def add(kind: str, appt: str, seq: int, payload: dict | None = None, event_id: str = "") -> Event:
        nonlocal t
        t += 20
        e = Event(event_id or f"evt_{len(out) + 1:03d}", kind, appt, seq, t, payload or {})
        out.append(e)
        return e

    for a in appts:
        add("appointment.booked", a, 1, {"copay_cents": appts[a]["copay_cents"]})
    add("appointment.cancelled", CANCELLED_BUT_CHARGED, 2)
    for a, info in appts.items():
        pay_seq = 3 if a == CANCELLED_BUT_CHARGED else 2
        if a == "A03":
            # the refund overtakes its own capture on the wire
            add("payment.refunded", a, 3, {"payment_ref": "pay_a03", "amount_cents": REFUNDED[a]})
        cap = add("payment.captured", a, pay_seq, capture_payload(a, info["copay_cents"]))
        if a in ("A01", "A04"):
            add(cap.type, a, cap.seq, cap.payload, event_id=cap.event_id)  # same webhook delivered twice
        if a in ("A02", "A07"):
            add(cap.type, a, cap.seq, cap.payload)  # processor retry under a new event id
        if a == "A11":
            add("payment.refunded", a, 3, {"payment_ref": "pay_a11", "amount_cents": REFUNDED[a]})
    return out


def settlement() -> dict[str, int]:
    """The processor's end-of-day file: what really moved, net, per appointment."""
    return {a: i["copay_cents"] - REFUNDED.get(a, 0) for a, i in appointments().items()}
