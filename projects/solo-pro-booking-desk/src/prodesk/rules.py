"""Pricing, card risk, underwriting and message reading. Pure functions: same inputs, same answer."""
import re
from datetime import date, datetime, timedelta

OPEN, CLOSE, STEP = 9 * 60, 18 * 60, 30
FEE_PCT, FEE_FLAT = 0.029, 30
BLOCK_AT, REVIEW_AT = 70, 40
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}".replace(".00", "")


def when(t: datetime) -> str:
    return f"{t:%a %b} {t.day} at {t.hour % 12 or 12}:{t:%M} {'am' if t.hour < 12 else 'pm'}"


def price(base: int, day: date, booked_minutes: int, recent_visits: int) -> tuple[int, list[str]]:
    pct, why = 0, []
    if day.weekday() >= 5:
        pct += 10
        why.append("Weekend +10%")
    if day.weekday() in (1, 2) and booked_minutes < 180:
        pct -= 15
        why.append("Quiet day 15% off")
    if recent_visits >= 3:
        pct -= 5
        why.append("Regular client 5% off")
    return round(base * (100 + pct) / 100), why


def processing_fee(total: int) -> int:
    return round(total * FEE_PCT) + FEE_FLAT


def risk(*, card_zip_matches: bool, new_card: bool, paid_before: int, total: int, typical: int, tip: int,
         declines_today: int) -> tuple[int, str, list[str]]:
    signals = [
        (new_card and not card_zip_matches, 40, "New card, billing ZIP does not match the client"),
        (declines_today >= 3, 45, f"{declines_today} declined tries on this card today"),
        (paid_before == 0, 15, "First payment from this client"),
        (typical > 0 and total > 2 * typical, 20, "More than twice your usual ticket"),
        (tip > (total - tip) // 2, 20, "Tip is over half the service price"),
    ]
    hit = [(points, why) for on, points, why in signals if on]
    score = min(100, sum(p for p, _ in hit))
    decision = "block" if score >= BLOCK_AT else "review" if score >= REVIEW_AT else "approve"
    return score, decision, [f"{why} (+{p})" for p, why in hit]


def underwrite(*, months: int, last30: int, prior60: int, payments: int, disputes: int) -> dict:
    """Offer a cash advance from the pro's own card history. Every input is shown to the pro."""
    monthly = (last30 + prior60) // 3
    trend = last30 / (prior60 / 2) if prior60 else 0
    rate = disputes / payments if payments else 0
    checks = [
        {"label": "Taking cards here for 3+ months", "value": f"{months} months", "ok": months >= 3},
        {"label": "At least $1,500 a month in card sales", "value": money(monthly), "ok": monthly >= 150_000},
        {"label": "Disputes at or under 1% of payments", "value": f"{rate:.1%}", "ok": rate <= 0.01},
    ]
    offer = 0
    if all(c["ok"] for c in checks):
        offer = min(int(monthly * 0.6), 500_000)
        if trend < 0.8:
            offer //= 2
        offer = offer // 5000 * 5000
    note = ""
    if offer and trend < 0.8:
        note = "Sales slowed in the last 30 days, so the offer is halved."
    return {"offer": offer, "fee": offer // 10, "holdback_pct": 12, "checks": checks, "note": note,
            "trend_pct": round(trend * 100) - 100 if prior60 else 0}


def intent(text: str) -> str:
    low = text.lower()
    if re.search(r"\b(cancel|cancell?ing)\b", low):
        return "cancel"
    if re.search(r"\b(move|resched\w*|instead|later|earlier|can'?t make|switch)\b", low):
        return "move"
    if re.search(r"\b(how much|price|cost|charge)\b", low):
        return "price"
    if re.search(r"\b(book|open|opening|available|anything|slot)\b", low) or any(d in low for d in WEEKDAYS):
        return "book"
    return "other"


def named_day(text: str, today: date) -> date | None:
    low = text.lower()
    if "tomorrow" in low:
        return today + timedelta(days=1)
    for i, name in enumerate(WEEKDAYS):
        if name in low:
            return today + timedelta(days=(i - today.weekday()) % 7 or 7)
    return None


def reword_problem(text: str, draft: str) -> str:
    """A model may only reword: every time and price must survive, and none may be added."""
    fact = r"\$[\d,.]*\d|\b\d{1,2}:\d{2}"
    if sorted(set(re.findall(fact, text))) != sorted(set(re.findall(fact, draft))):
        return "changed a time or price"
    missing = [d for d in re.findall(r"\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\b", draft) if d not in text]
    return "dropped a day" if missing else ""
