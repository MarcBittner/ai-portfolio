"""The 600 made-up orders. The same seed gives the same orders every start."""

import random
from dataclasses import dataclass
from datetime import date, timedelta

TODAY = date(2026, 12, 28)
STEPS = ("called", "signed", "paperwork", "shipped", "reordered")
CHANNELS = {  # orders, and how many of each insurer group among them
    "TV ads": (150, {"Medicare": 112, "Medicaid": 19, "Commercial plan": 19}),
    "Web search": (200, {"Medicare": 50, "Medicaid": 66, "Commercial plan": 84}),
    "Doctor referral": (150, {"Medicare": 54, "Medicaid": 44, "Commercial plan": 52}),
    "Health fairs": (100, {"Medicare": 30, "Medicaid": 34, "Commercial plan": 36}),
}
# Chance of passing each step, by insurer group only: no channel is better than another.
PASS = {
    "Medicare": (0.72, 0.50, 0.92, 0.76),
    "Medicaid": (0.72, 0.85, 0.92, 0.76),
    "Commercial plan": (0.72, 0.85, 0.92, 0.76),
}
# Value of one shipment in dollars, by the step an order stops at (4 means it was ordered again).
VALUE = ((110, 190), (250, 430), (200, 340), (200, 340), (180, 360))

REASON_MIX = (
    {"not_reached": 70, "cost": 48, "elsewhere": 30, "insurer_wait": 8, "unclear": 12},
    {"signature": 44, "order_date": 16, "quantity": 12, "practitioner": 10, "description": 8,
     "beneficiary": 5, "no_order": 13, "not_reached": 9, "elsewhere": 5, "unclear": 8},
    {"delivery": 10, "cost": 6, "insurer_wait": 6, "unclear": 2},
    {"has_supplies": 30, "not_reached": 22, "elsewhere": 8, "cost": 3, "unclear": 3},
)

OPENERS = ("", "", "10/3 ", "Fri pm: ", "Checked file. ", "2nd pass - ", "Per queue review, ", "AM: ", "Follow-up: ")
CLOSERS = ("", "", "", " Will look again Mon.", " -kept open", " Flagged.", " See tracker.", " Next touch 1 wk.")

PHRASES = {
    "signature": (
        "order came back from dr office, not signed", "sig line blank on the written order",
        "they faxed it w/o signature", "doctor's signature missing", "only a stamp where the dr should sign, can't use",
        "form is filled in but nobody signed it", "need wet or e-sig from prescriber, none on copy",
        "date and items fine. signature line empty", "rec'd order unsigned", "prescriber forgot to sign pg 1",
        "date is there now, still no sig", "pt says dr already signed. our copy: not signed", "initials by the MA only, prescriber line empty",
    ),
    "order_date": (
        "no date on the order", "order date field left empty", "signed but undated - can't tell when written",
        "dr office sent it with date blank", "missing order dt", "the date line on the rx is empty",
        "qty and sig ok, date of order not filled in", "undated form returned",
        "sig ok this time, but written when? nothing there", "fax header has a date, the order itself doesn't",
    ),
    "quantity": (
        "qty not written on order", "order doesn't say how many per month", "quantity box blank",
        "lists the item but no count", "need qty to dispense, left off", "how many? office didn't fill it in",
        "amount to ship missing from the order", "signed + dated, no quantity",
        "asks for monthly supply but never says the number",
    ),
    "description": (
        "order doesn't say what item", "item line is blank", "just says 'supplies', not which ones",
        "no product description or code on the form", "description of item missing", "can't tell what was ordered from the rx",
        "item field left empty by office",
    ),
    "practitioner": (
        "can't tell which dr - no name or NPI", "prescriber name and NPI both blank", "no NPI, no printed name on order",
        "signature is a scribble and no name/NPI anywhere", "ordering practitioner not identified",
        "office left the provider name box empty",
        "signed, but by whom? no name, no NPI",
    ),
    "beneficiary": (
        "patient name/Medicare ID not on the form", "order has no name or member ID on it",
        "can't match order to file, name and MBI blank", "top section w/ patient name + number left empty",
        "ID and name missing from rx",
    ),
    "no_order": (
        "still nothing from dr office", "no written order received", "asked the practice twice, order never arrived",
        "waiting on the Rx, not in fax inbox", "doctor hasn't sent the order at all", "nothing on file from prescriber yet",
        "office says they'll send the order, haven't",
        "called dr office again, no answer, still no order", "have chart notes but not the order itself",
    ),
    "not_reached": (
        "no answer x3", "left vm again", "phone rings out, no call back", "can't reach them", "number goes to voicemail",
        "texted twice, silence", "didn't pick up", "mailbox full, couldn't leave msg",
        "tried pt to get new date for call, nothing",
    ),
    "cost": (
        "says copay is too high", "balked at the out of pocket amount", "can't afford their share right now",
        "asked about price, wants to think, too expensive", "won't pay the deductible", "cost concern, on hold",
        "wants to wait until deductible resets",
    ),
    "elsewhere": (
        "went with another supplier", "already gets these from a different company", "told us they switched vendors",
        "cancelled, using local pharmacy instead", "not interested, has another provider", "moved to competitor",
        "no need to chase the dr, pt is with another co now",
    ),
    "insurer_wait": (
        "prior auth still pending at plan", "waiting on insurer approval", "plan reviewing, no decision yet",
        "auth submitted, payer hasn't answered", "coverage check open with the insurance",
        "dr sent everything, now sits with the plan",
    ),
    "has_supplies": (
        "still has plenty at home", "says they have a box and a half left", "not running low yet, asked us to wait",
        "stocked up, skip this month", "has extra from last delivery",
    ),
    "delivery": (
        "address came back undeliverable", "item out of stock, backordered", "courier couldn't get into bldg",
        "need new ship-to address", "warehouse short on the size",
    ),
    "unclear": (
        "see fax", "same as last week", "waiting.", "something off w/ file, ask billing", "called, will follow up",
        "issue with paperwork", "office checking on it", "pending - see prior note", "??", "needs attention",
        "they said it's taken care of but nothing changed", "sig and date and qty all a mess, redo?",
    ),
}


@dataclass(frozen=True)
class Order:
    number: str
    channel: str
    insurer: str
    value: int
    dates: tuple  # one date per step, None from the step it has not reached
    note: str
    truth: str  # the made-up real cause; only replies.py may use it

    @property
    def stopped_at(self) -> int | None:
        """Index of the step pair it stands still at, or None once it was ordered again."""
        done = sum(d is not None for d in self.dates)
        return None if done == len(STEPS) else done - 1


def quotas(total: int, mix: dict) -> list:
    """Split total in the proportions of mix, to the last order."""
    scale = total / sum(mix.values())
    out = {k: int(v * scale) for k, v in mix.items()}
    by_rest = sorted(mix, key=lambda k: (mix[k] * scale) % 1, reverse=True)
    for k in by_rest[: total - sum(out.values())]:
        out[k] += 1
    return [k for k, n in out.items() for _ in range(n)]


def build(seed: int = 41) -> list:
    rng = random.Random(seed)
    rows = []
    for channel, (_, insurers) in CHANNELS.items():
        for insurer, n in insurers.items():
            left, stops = n, []
            for step, rate in enumerate(PASS[insurer]):
                lost = left - round(left * rate)
                stops += [step] * lost
                left -= lost
            stops += [4] * left
            rows += [(channel, insurer, s) for s in stops]
    rng.shuffle(rows)
    reasons = []
    for step, mix in enumerate(REASON_MIX):
        codes = quotas(sum(r[2] == step for r in rows), mix)
        rng.shuffle(codes)
        reasons.append(codes)
    orders, used = [], set()
    for i, (channel, insurer, stop) in enumerate(rows):
        called = date(2026, 7, 15) + timedelta(rng.randrange(81))
        dates = [called]
        for low, high in ((1, 10), (3, 25), (2, 10), (28, 40))[:stop]:
            dates.append(dates[-1] + timedelta(rng.randint(low, high)))
        dates += [None] * (len(STEPS) - len(dates))
        truth = note = ""
        if stop < 4:
            truth = reasons[stop].pop()
            for _ in range(200):
                note = rng.choice(OPENERS) + rng.choice(PHRASES[truth]) + "." + rng.choice(CLOSERS)
                note = note.replace("?.", "?").replace("..", ".")
                if note not in used:
                    break
            used.add(note)
        orders.append(Order(f"R-{10001 + i}", channel, insurer, rng.randrange(*VALUE[stop], 5), tuple(dates), note, truth))
    return orders


ORDERS = build()
