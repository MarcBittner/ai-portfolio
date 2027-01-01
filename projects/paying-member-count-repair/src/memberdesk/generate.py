"""One made-up month of an online legal help service. Same settings and seed, same month."""

import json
import random
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")
MONTH_START = datetime(2025, 12, 1, tzinfo=PACIFIC)
READ_AT = datetime(2026, 1, 15, tzinfo=PACIFIC)
TRIAL_DAYS = 7
PRICE_CENTS = 3999

# Planted on purpose, to show that the warehouse holds them back.
PLANTED_LEAKS = [
    {"page_path": "/documents/divorce-agreement", "document_name": "Divorce Agreement"},
    {"page_path": "/documents/eviction-notice-reply", "document_name": "Reply to an Eviction Notice"},
    {"page_path": "https://members.example/documents/bankruptcy-petition?email=someone%40mail.example", "document_name": "Petition"},
]


@dataclass(frozen=True)
class Params:
    seed: int = 20251201
    visitors: int = 7682
    trial_rate: float = 0.14
    pay_rate: float = 10 / 14
    refused_share: float = 0.04
    second_try_share: float = 0.08
    comeback_share: float = 0.03
    november_visitors: int = 1700
    retry_share: float = 0.03
    refund_share: float = 0.03
    double_report_share: float = 0.02


def millis(moment: datetime) -> int:
    return int(moment.timestamp() * 1000)


def utc_naive(moment: datetime) -> datetime:
    return moment.astimezone(UTC).replace(tzinfo=None)


class _Month:
    def __init__(self, params: Params):
        self.p = params
        self.rng = random.Random(params.seed)
        self.sends: list[tuple[int, dict]] = []
        self.bills: list[dict] = []
        self.bill_count = 0

    def event(self, user, kind, at, props=None, late=timedelta(0)):
        event = {
            "event_type": kind,
            "user_id": user,
            "device_id": "device-" + user,
            "time": millis(at),
            "insert_id": f"{self.rng.getrandbits(96):024x}",
            "event_properties": json.dumps(props or {}),
        }
        self.sends.append((millis(at + late), event))
        if self.rng.random() < self.p.retry_share:
            self.sends.append((millis(at + late + timedelta(seconds=30)), event))

    def report(self, user, status, at, product="membership", bill=None):
        if bill is None:
            self.bill_count += 1
            bill = f"bill-{self.bill_count:06d}"
        row = {"bill_id": bill, "user_id": user, "product": product, "status": status,
               "amount_cents": PRICE_CENTS, "bill_time": utc_naive(at)}
        copies = 2 if self.rng.random() < self.p.double_report_share else 1
        for copy in range(copies):
            self.bills.append({**row, "report_id": f"{bill}-{status}-{copy}", "reported_at": utc_naive(at + timedelta(minutes=5 * copy))})
        return bill

    def message(self, user, at, version, sent_from, late=timedelta(0)):
        self.event(user, "Membership Started", at, {"checkout_version": version, "sent_from": sent_from}, late)

    def start_trial(self, user, at, version, late=timedelta(0)):
        if version == "new":
            self.message(user, at, version, "button press")
        self.message(user, at + timedelta(seconds=4), version, "thank-you page", late)
        self.event(user, "Trial Started", at + timedelta(seconds=2))

    def first_bill(self, user, start):
        due = start + timedelta(days=TRIAL_DAYS, minutes=self.rng.randrange(1, 40))
        if self.rng.random() < self.p.refund_share:
            bill = self.report(user, "paid", due)
            self.report(user, "refunded", due + timedelta(days=1), bill=bill)
            return
        if self.rng.random() < 0.01:
            self.report(user, "paid", due - timedelta(seconds=40), product="document")
        self.report(user, "paid", due)

    def visitor(self, user, day, version):
        p, rng = self.p, self.rng
        at = day + timedelta(hours=rng.randrange(8, 21), minutes=rng.randrange(60), seconds=rng.randrange(60))
        if rng.random() < 0.3:
            self.event(user, "Document Viewed", at - timedelta(minutes=3), {"page_path": "/documents/library"})
        self.event(user, "Checkout Viewed", at, {"checkout_version": version, "page_path": "/checkout"})
        press = at + timedelta(minutes=2)
        outcome = rng.random()
        if outcome < p.refused_share:
            self.report(user, "card_refused", press)
            if version == "new":
                self.message(user, press, version, "button press")
            return
        if outcome >= p.refused_share + p.trial_rate:
            return
        if rng.random() < p.second_try_share:
            self.report(user, "card_refused", press)
            if version == "new":
                self.message(user, press, version, "button press")
            press += timedelta(minutes=3)
        late = timedelta(days=9) if day.month == 12 and day.day >= 20 and rng.random() < 0.01 else timedelta(0)
        self.start_trial(user, press, version, late)
        if rng.random() < p.comeback_share:
            self.report(user, "paid", datetime(2025, 8, 1 + rng.randrange(28), 12, tzinfo=PACIFIC))
        if rng.random() < p.pay_rate:
            self.first_bill(user, press)
        elif rng.random() < 0.5:
            self.report(user, "declined", press + timedelta(days=TRIAL_DAYS))


def month(params: Params = Params()) -> dict:
    m = _Month(params)
    for n in range(params.november_visitors):
        m.visitor(f"n{n:05d}", datetime(2025, 11, 24 + n % 7, tzinfo=PACIFIC), "current")
    for n in range(params.visitors):
        version = "new" if m.rng.random() < 0.5 else "current"
        m.visitor(f"v{n:05d}", datetime(2025, 12, 1 + n % 31, tzinfo=PACIFIC), version)
    # One trial whose first bill is paid at 11:30 PM Pacific on December 31, January in UTC.
    start = datetime(2025, 12, 24, 23, 10, tzinfo=PACIFIC)
    m.event("last-night", "Checkout Viewed", start - timedelta(minutes=2), {"checkout_version": "current", "page_path": "/checkout"})
    m.start_trial("last-night", start, "current")
    m.report("last-night", "paid", datetime(2025, 12, 31, 23, 30, tzinfo=PACIFIC))
    for n, leak in enumerate(PLANTED_LEAKS):
        m.event(f"leak{n}", "Document Viewed", datetime(2025, 12, 4 + n, 10, tzinfo=PACIFIC), leak)
    m.sends.sort(key=lambda send: send[0])
    return {"sends": m.sends, "bills": m.bills}
