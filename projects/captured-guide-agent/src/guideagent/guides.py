"""Captured guides: what a person did once, with the words they saw on each control."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    action: str  # click | type
    role: str
    label: str
    means: tuple = ()  # words that describe the same intent
    value: str = ""


@dataclass(frozen=True)
class Guide:
    slug: str
    title: str
    ask: str  # sample request
    steps: tuple
    done: str  # fact the app must hold afterwards


GUIDES = {
    g.slug: g
    for g in (
        Guide(
            "invite",
            "Invite a teammate",
            "Invite sam@example.com as an editor",
            (
                Step("click", "link", "Team"),
                Step("click", "button", "Invite teammate", ("invite", "add", "member", "teammate")),
                Step("type", "textbox", "Email address", ("email",), "{email}"),
                Step("type", "textbox", "Role", ("role",), "{role}"),
                Step("click", "button", "Send invite", ("send", "invite", "invitation")),
            ),
            "invited {email} as {role}",
        ),
        Guide(
            "invoice",
            "Download an invoice",
            "Get me the September invoice",
            (
                Step("click", "link", "Billing"),
                Step("click", "link", "Invoices", ("invoices", "receipts")),
                Step("click", "button", "Download {month_title} invoice", ("{month}", "invoice", "receipt", "download")),
            ),
            "downloaded {month} invoice",
        ),
        Guide(
            "seats",
            "Change the number of seats",
            "We need 12 seats",
            (
                Step("click", "link", "Billing"),
                Step("click", "button", "Change seats", ("change", "manage", "seats")),
                Step("type", "textbox", "Number of seats", ("seats", "number"), "{seats}"),
                Step("click", "button", "Update plan", ("update", "save", "plan")),
            ),
            "seats set to {seats}",
        ),
        Guide(
            "sso",
            "Require single sign-on",
            "Make everyone use single sign-on",
            (
                Step("click", "link", "Security"),
                Step("click", "switch", "Require single sign-on", ("require", "enforce", "sso", "single", "sign-on")),
                Step("click", "button", "Save security settings", ("save", "settings", "security")),
            ),
            "single sign-on required",
        ),
    )
}


def understand(request: str) -> tuple[Guide, dict] | None:
    """Pick the guide and pull its values out of a plain-words request. Rules only: a wrong guide is worse than no guide."""
    text = request.lower()[:300]
    email = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text)
    seats = re.search(r"\b(\d{1,4})\s+seats?\b|\bseats?\s+(?:to\s+)?(\d{1,4})\b", text)
    month = re.search(r"\b(september|october)\b", text)
    if email and re.search(r"\b(invite|add)\b", text):
        role = re.search(r"\b(admin|editor|viewer)\b", text)
        return GUIDES["invite"], {"email": email.group(0).rstrip("."), "role": role.group(1) if role else "viewer"}
    if month and re.search(r"\b(invoice|receipt|bill)\b", text):
        return GUIDES["invoice"], {"month": month.group(1), "month_title": month.group(1).title()}
    if seats:
        return GUIDES["seats"], {"seats": seats.group(1) or seats.group(2)}
    if re.search(r"\b(sso|single sign[- ]on)\b", text) and not re.search(r"\b(off|disable|stop|remove)\b", text):
        return GUIDES["sso"], {}
    return None


def fill(template: str, values: dict) -> str:
    return template.format(**values)
