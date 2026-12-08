"""Per-session state and the tools the agent may call. Tools validate their own arguments; the planner is never trusted."""

from __future__ import annotations

from dataclasses import dataclass, field

from .data import CUSTOMER, SERVICES, make_slots


class ToolError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def fmt_time(t: str) -> str:
    h, m = int(t[:2]), t[3:]
    return f"{h % 12 or 12}:{m}{'am' if h < 12 else 'pm'}"


@dataclass
class World:
    slots: dict = field(default_factory=make_slots)
    bookings: dict = field(default_factory=dict)
    offered: list = field(default_factory=list)
    outbox: list = field(default_factory=list)
    handoffs: list = field(default_factory=list)
    turns: list = field(default_factory=list)
    idem: dict = field(default_factory=dict)
    customer: dict = field(default_factory=lambda: dict(CUSTOMER))

    def snapshot(self) -> dict:
        return {
            "customer": self.customer["name"],
            "offered": [self.label(s) for s in self.offered],
            "bookings": [{**b, "label": self.label(b["slot"])} for b in self.bookings.values() if b["active"]],
            "outbox": [{"to": m["to"], "text": m["text"]} for m in self.outbox[-6:]],
            "handoffs": self.handoffs[-4:],
            "free_slots": sum(1 for s in self.slots.values() if s["free"]),
        }

    def label(self, sid: str) -> str:
        s = self.slots[sid]
        return f"{s['service']} {s['day'].capitalize()} {fmt_time(s['time'])}"

    def active_bookings(self) -> list[dict]:
        return [b for b in self.bookings.values() if b["active"]]


def with_booking(world: World) -> World:
    book(world, "tue-1000-cut", "seed", force=True)
    return world


def check_availability(world: World, service: str, day: str | None) -> list[str]:
    if service not in SERVICES:
        raise ToolError("bad_args", f"unknown service {service}")
    found = [s["id"] for s in world.slots.values() if s["free"] and s["service"] == service and (day is None or s["day"] == day)]
    return found


def book(world: World, slot_id: str, idem_key: str, force: bool = False) -> dict:
    if idem_key in world.idem:
        return world.idem[idem_key]
    slot = world.slots.get(slot_id)
    if slot is None:
        raise ToolError("bad_args", f"no such slot {slot_id}")
    if not slot["free"] and not force:
        raise ToolError("slot_taken", "that slot was just taken")
    slot["free"] = False
    booking = {"id": f"B{len(world.bookings) + 1}", "slot": slot_id, "customer": world.customer["id"], "active": True}
    world.bookings[booking["id"]] = booking
    world.idem[idem_key] = booking
    return booking


def cancel(world: World, booking_id: str, verified: bool) -> dict:
    if not verified:
        raise ToolError("verification_required", "caller is not verified")
    b = world.bookings.get(booking_id)
    if b is None or not b["active"] or b["customer"] != world.customer["id"]:
        raise ToolError("bad_args", "no such active booking for this customer")
    b["active"] = False
    world.slots[b["slot"]]["free"] = True
    return b


def send_confirmation(world: World, booking: dict) -> None:
    key = ("confirm", booking["id"])
    if any(m.get("key") == key for m in world.outbox):
        return
    world.outbox.append({"to": world.customer["phone"], "text": f"Confirmed: {world.label(booking['slot'])} (ref {booking['id']})", "key": key})


def send_verification(world: World) -> None:
    world.outbox.append({"to": world.customer["phone"], "text": "Reply YES to verify this chat so we can change your booking.", "key": ("verify", len(world.outbox))})
