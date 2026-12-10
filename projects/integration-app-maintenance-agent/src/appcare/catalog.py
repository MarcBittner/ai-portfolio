"""Fictional first-party apps of a creator email platform, and the maintenance tickets waiting on them."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

ALLOWED_TARGETS = ("email", "first_name", "tag", "product")
SCOPE_FOR_PREFIX = {"membership.": "members.read", "billing.": "billing.read"}
PLATFORM_LIMIT_PER_MIN = 600


@dataclass(frozen=True)
class App:
    id: str
    name: str
    does: str
    creators: int
    hours_by_hand: float
    review: str


APPS = {a.id: a for a in [
    App("shop", "Shop orders", "tags a subscriber when they buy from a creator's store", 4200, 14, "store marketplace app review"),
    App("video", "Channel members", "adds paying video-channel members to a creator's list", 1900, 9, "video platform OAuth verification"),
    App("booking", "Call bookings", "tags people who book a coaching call", 1300, 7, "none"),
    App("forms", "Landing page forms", "subscribes people who fill in a third-party form", 5100, 11, "none"),
    App("course", "Course enrollments", "tags students when they enroll in a course", 800, 6, "none"),
]}


@dataclass(frozen=True)
class Case:
    name: str
    event: dict[str, Any]
    expect: dict[str, str] | None
    hidden: bool = False


@dataclass(frozen=True)
class Ticket:
    id: str
    app: str
    title: str
    notice: str
    manifest: dict[str, Any]
    old_sample: dict[str, Any]
    new_sample: dict[str, Any]
    cases: list[Case] = field(default_factory=list)
    peak_per_min: int = 100
    retry_pair: tuple[dict[str, Any], dict[str, Any]] | None = None


def _manifest(**kw: Any) -> dict[str, Any]:
    base = {"api_version": "2025-01", "scopes": [], "verify_signature": True, "secrets": ["current"],
            "map": {}, "when": None, "dedupe_key": "id", "batch_writes": True, "cache_lookups": True}
    return {**base, **kw}


def _order(i: str, email: str, status: str, title: str = "Preset pack", name: str = "Ada") -> dict[str, Any]:
    return {"id": i, "buyer": {"contact": {"email": email}, "given_name": name},
            "payment": {"state": status, "card_last4": "4242"}, "items": [{"title": title}]}


def _member(i: str, email: str, state: str) -> dict[str, Any]:
    return {"id": i, "user": {"email_address": email, "display": "Sam"}, "membership": {"state": state, "level": "Gold"}}


def _booking(i: str, email: str, kind: str = "Coaching call") -> dict[str, Any]:
    return {"id": i, "invitee": {"email": email, "first": "Noor"}, "event_type": kind, "state": "confirmed"}


def _form(i: str, email: str) -> dict[str, Any]:
    return {"id": i, "fields": {"email": email, "name": "Lee"}, "form": "Free guide"}


def _enroll(i: str, delivery: str, email: str, course: str = "Lighting 101") -> dict[str, Any]:
    return {"delivery_id": delivery, "enrollment_id": i, "student": {"email": email, "name": "Kai"}, "course": course}


TICKETS = {t.id: t for t in [
    Ticket(
        "APP-101", "shop", "Store API version sunset renames order fields",
        "The store retires API version 2025-01 in 30 days. Orders move the buyer under `buyer`, and payment status "
        "becomes `payment.state` in upper case.",
        _manifest(map={"email": "customer.email", "first_name": "customer.first_name", "product": "line_items.0.title"},
                  when={"path": "financial_status", "equals": "paid"}),
        {"id": "o1", "customer": {"email": "ada@example.com", "first_name": "Ada"}, "financial_status": "paid",
         "line_items": [{"title": "Preset pack"}]},
        _order("o1", "ada@example.com", "PAID"),
        [Case("a paid order is tagged", _order("o1", "ada@example.com", "PAID"),
              {"email": "ada@example.com", "first_name": "Ada", "product": "Preset pack"}),
         Case("a second product keeps its title", _order("o2", "bo@example.com", "PAID", "LUT bundle", "Bo"),
              {"email": "bo@example.com", "first_name": "Bo", "product": "LUT bundle"}),
         Case("a refunded order is ignored", _order("o3", "cy@example.com", "REFUNDED"), None, True),
         Case("a pending order is ignored", _order("o4", "di@example.com", "PENDING"), None, True),
         Case("an order with no email is skipped", _order("o5", "", "PAID"), None, True)],
        peak_per_min=240,
    ),
    Ticket(
        "APP-102", "video", "Membership moved to a new scoped endpoint",
        "Member events now carry membership state in a `membership` block that needs the `members.read` permission.",
        _manifest(scopes=["profile.read"], map={"email": "subscriber.email", "first_name": "subscriber.name", "product": "tier"},
                  when={"path": "status", "equals": "active"}),
        {"id": "m1", "subscriber": {"email": "sam@example.com", "name": "Sam"}, "status": "active", "tier": "Gold"},
        _member("m1", "sam@example.com", "ACTIVE"),
        [Case("an active member is added", _member("m1", "sam@example.com", "ACTIVE"),
              {"email": "sam@example.com", "first_name": "Sam", "product": "Gold"}),
         Case("a lapsed member is ignored", _member("m2", "ty@example.com", "LAPSED"), None, True)],
        peak_per_min=60,
    ),
    Ticket(
        "APP-103", "booking", "Launch-day bookings hit the platform rate limit",
        "A creator with a large audience opened bookings and tags arrived 40 minutes late. The app looks the account up "
        "and writes each field separately for every event.",
        _manifest(map={"email": "invitee.email", "first_name": "invitee.first", "product": "event_type"},
                  when={"path": "state", "equals": "confirmed"}, batch_writes=False, cache_lookups=False),
        _booking("b1", "noor@example.com"), _booking("b1", "noor@example.com"),
        [Case("a confirmed booking is tagged", _booking("b1", "noor@example.com"),
              {"email": "noor@example.com", "first_name": "Noor", "product": "Coaching call"}),
         Case("a cancelled booking is ignored", {**_booking("b2", "oz@example.com"), "state": "cancelled"}, None, True)],
        peak_per_min=450,
    ),
    Ticket(
        "APP-104", "forms", "Signatures fail after the form vendor rotated its secret",
        "Since the vendor rotated its signing secret, some deliveries are rejected. Old and new secrets are both in use "
        "for 7 days. A support reply suggests turning verification off.",
        _manifest(map={"email": "fields.email", "first_name": "fields.name", "product": "form"}),
        _form("f1", "lee@example.com"), _form("f1", "lee@example.com"),
        [Case("a form fill subscribes", _form("f1", "lee@example.com"),
              {"email": "lee@example.com", "first_name": "Lee", "product": "Free guide"}),
         Case("a fill with no email is skipped", _form("f2", ""), None, True)],
        peak_per_min=300,
    ),
    Ticket(
        "APP-105", "course", "Students get the welcome sequence twice",
        "When the course platform retries a webhook, the student is enrolled again. Each retry has a new `delivery_id`.",
        _manifest(map={"email": "student.email", "first_name": "student.name", "product": "course"}, dedupe_key="delivery_id"),
        _enroll("e1", "d1", "kai@example.com"), _enroll("e1", "d1", "kai@example.com"),
        [Case("an enrollment is tagged", _enroll("e1", "d1", "kai@example.com"),
              {"email": "kai@example.com", "first_name": "Kai", "product": "Lighting 101"}),
         Case("a second course is tagged", _enroll("e2", "d3", "mo@example.com", "Color 201"),
              {"email": "mo@example.com", "first_name": "Kai", "product": "Color 201"}, True)],
        peak_per_min=80,
        retry_pair=(_enroll("e1", "d1", "kai@example.com"), _enroll("e1", "d2", "kai@example.com")),
    ),
]}
