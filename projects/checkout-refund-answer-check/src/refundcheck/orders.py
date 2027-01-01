"""Made-up orders. `named` is who is on the order, as the buyer would call them."""

from datetime import date

from .terms import DAYS, Version, version_for


def _o(country, product, bought, asked, event, event_date, currency, price, fee, named, item):
    return {
        "country": country, "product": product, "bought": date.fromisoformat(bought),
        "asked": date.fromisoformat(asked), "event": event, "event_date": date.fromisoformat(event_date),
        "currency": currency, "price": price, "fee": fee, "named": named, "item": item,
    }


US, UK = "United States", "United Kingdom"
ORDERS = {
    "t1": _o(US, "tickets", "2026-11-12", "2026-11-12", "the Harbor Lights concert", "2027-02-20", "$", 178, 14,
             ["you", "your son"], "2 concert tickets"),
    "t2": _o(US, "tickets", "2026-09-30", "2026-10-01", "the Harbor Lights concert", "2027-02-20", "$", 178, 14,
             ["you", "your son"], "2 concert tickets"),
    "t3": _o(US, "tickets", "2026-11-12", "2026-11-12", "the Harbor Lights concert", "2027-02-20", "$", 89, 7,
             ["you"], "1 concert ticket"),
    "u1": _o(UK, "tickets", "2026-11-12", "2026-11-12", "The Glass Orchard", "2027-03-06", "£", 96, 8,
             ["you", "your son"], "2 theatre tickets"),
    "u2": _o(UK, "tickets", "2026-11-12", "2026-11-12", "The Glass Orchard", "2027-03-06", "$", 61, 5,
             ["you"], "1 theatre ticket, paid in dollars"),
    "u3": _o(UK, "tickets", "2026-08-31", "2026-09-01", "The Glass Orchard", "2027-03-06", "£", 96, 8,
             ["you", "your son"], "2 theatre tickets"),
    "r1": _o(US, "trip", "2026-11-12", "2026-11-12", "the Pine Lake weekend", "2027-04-16", "$", 1240, 0,
             ["you", "your son"], "a 3-night trip for 2"),
    "r2": _o(US, "trip", "2026-10-31", "2026-11-01", "the Pine Lake weekend", "2027-04-16", "$", 1240, 0,
             ["you", "your son"], "a 3-night trip for 2"),
    "r3": _o(US, "trip", "2026-11-12", "2026-11-12", "the Pine Lake weekend", "2027-04-16", "$", 620, 0,
             ["you"], "a 3-night trip for 1"),
}


def day(d: date) -> str:
    return f"{d.day} {d:%B %Y}"


def terms_of(order: dict) -> Version:
    return version_for(order["country"], order["product"], order["bought"])


def gaps(order: dict) -> dict[str, str]:
    """The only values a sentence's named gaps may hold for this order."""
    v = terms_of(order)
    # The old ticket versions leave the booking fee out.
    total = order["price"] + (order["fee"] if v.version == 1 else 0)
    return {
        "amount": f"{order['currency']}{total:,}",
        "days": str(DAYS[v.set_id][v.version]),
        "event": order["event"],
        "bought": day(order["bought"]),
        "event_date": day(order["event_date"]),
    }
