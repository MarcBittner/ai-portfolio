"""Invented source exports: billing, CRM, product and marketing, each with its own habits."""

import random
from datetime import date, timedelta

AS_OF = date(2026, 12, 15)
MONTHS = [date(2026, m, 1) for m in range(4, 12)]
CHANNELS = ["search", "referral", "pharmacy partner", "tv"]
PRICE = {"essential": 2900, "plus": 4500}
SPEND = {"search": 9000, "referral": 1500, "pharmacy partner": 4000, "tv": 7000}


def next_month(d: date) -> date:
    return date(d.year + d.month // 12, d.month % 12 + 1, 1)


def _channel(rng: random.Random, month: date) -> str:
    weights = [40, 25, 20, 15]
    if month.month in (9, 10):
        weights = [30, 18, 14, 60]
    return rng.choices(CHANNELS, weights)[0]


def generate(seed: int = 7) -> dict[str, list[tuple]]:
    rng = random.Random(seed)
    subs, contacts, devices, calls, spend = [], [], [], [], []
    signups = [(m, i) for m in MONTHS for i in range({4: 520, 9: 330, 10: 340}.get(m.month, 190))]
    for n, (month, _) in enumerate(signups, start=1):
        email = f"family{n:05d}@example.com"
        start = month + timedelta(days=rng.randrange(28))
        channel = _channel(rng, month)
        plan = rng.choices(["essential", "plus"], [60, 40])[0]
        slow = rng.random() < (0.55 if channel == "tv" else 0.14)
        activated = start + timedelta(days=rng.randint(9, 30) if slow else rng.randint(1, 6))
        engaged = rng.random() > (0.55 if slow else 0.18)
        serial = f"PH-{n:05d}"
        devices.append((serial, email, activated))

        hazard = 0.022 * (3.0 if slow else 1) * (1.8 if not engaged else 1)
        open_from, ended, churned_on = start, False, None
        m = next_month(month)
        while m <= MONTHS[-1] and not ended:
            day = m + timedelta(days=rng.randrange(2, 26))
            roll = rng.random()
            row = [open_from, day, None]
            if roll < hazard:
                row[2], ended, churned_on = rng.choices(["customer_cancel", "payment_failed"], [80, 20])[0], True, day
            elif roll < hazard + 0.020:
                row[2], new_plan, gap = "plan_change", "plus" if plan == "essential" else "essential", 0
            elif roll < hazard + 0.035:
                row[2], new_plan, gap = "pause", plan, rng.randint(20, 75)
            elif roll < hazard + 0.050:
                row[2], new_plan, gap = "payment_failed", plan, rng.randint(2, 11)
            else:
                row = None
            if row:
                subs.append((f"SUB-{len(subs) + 1:06d}", email, plan, *row, PRICE[plan]))
                if not ended:
                    open_from, plan = row[1] + timedelta(days=gap), new_plan
                    if open_from > day:
                        m = next_month(open_from.replace(day=1))
                        if open_from > AS_OF:
                            ended = True
                        continue
            m = next_month(m)
        if not ended:
            subs.append((f"SUB-{len(subs) + 1:06d}", email, plan, open_from, None, None, PRICE[plan]))

        marked = churned_on + timedelta(days=rng.randint(0, 9)) if churned_on and rng.random() < 0.7 else None
        contacts.append((f"C-{len(contacts) + 1:06d}", email, channel, start, marked))
        if rng.random() < 0.07:
            messy = f"  {email.replace('family', 'Family')} "
            contacts.append((f"C-{len(contacts) + 1:06d}", messy, channel, start + timedelta(days=2), None))

        for cm in MONTHS:
            if activated >= next_month(cm) or (churned_on and churned_on < cm):
                continue
            answered = rng.randint(6, 28) if engaged else rng.randint(0, 6)
            if rng.random() < 0.025 or (churned_on and churned_on < next_month(cm) and rng.random() < 0.5):
                answered = 0
            calls.append((serial, cm, 30, answered))

    for m in MONTHS:
        for c in CHANNELS:
            boost = 3 if c == "tv" and m.month in (9, 10) else 1
            spend.append((m, c, SPEND[c] * boost * 100))
    return {"billing_subscriptions": subs, "crm_contacts": contacts, "product_devices": devices,
            "product_checkins": calls, "marketing_spend": spend}


def broken_billing(rows: list[tuple]) -> list[tuple]:
    """A half-finished billing export: many rows missing, one page sent twice."""
    kept = rows[: int(len(rows) * 0.62)]
    return kept + kept[:140]
