"""Makes the invented half years: bills, answers and reduction lines, from a seed.

A world is plain data. `truth` records what was planted, before anything reads the bills.
"""

import random
from dataclasses import dataclass, field
from datetime import date, timedelta

FIRST_DAY = date(2026, 7, 1)
LAST_DAY = date(2026, 12, 31)
DAY = timedelta(days=1)

INSURERS = ["Harbor Mutual", "Cedar Plain Health", "Lantern Row", "Northfield Assurance", "Bluewater Benefit", "Granite Step"]
SITES = ["Millbrook", "Eastfield", "Rivergate", "Oak Hollow", "Sumner Point"]
# code, plain name, agreed price in cents, needs a code addition
TESTS = [
    ("T-118", "hereditary cancer panel", 41000, False),
    ("T-124", "blood count", 1100, False),
    ("T-131", "kidney function panel", 1500, False),
    ("T-147", "thyroid check", 2400, False),
    ("T-204", "blood thinner gene test", 12000, True),
    ("T-216", "cholesterol panel", 1900, False),
    ("T-233", "long-term sugar test", 1400, False),
    ("T-250", "iron level", 900, False),
    ("T-310", "respiratory virus panel", 14000, True),
    ("T-322", "urine culture", 1300, False),
    ("T-347", "hormone level", 3600, False),
    ("T-412", "vitamin D level", 2200, False),
    ("T-428", "allergy screen", 4800, False),
    ("T-505", "tissue exam", 9500, False),
]
PRICES = {code: price for code, _, price, _ in TESTS}
NAMES = {code: name for code, name, _, _ in TESTS}
ADDITION_TESTS = {code for code, _, _, needs in TESTS if needs}
ADDITION = "K7"
CHECKS_ADDITION = {"Cedar Plain Health", "Lantern Row", "Northfield Assurance"}
BASE_REFUSAL = {197: 0.02, 50: 0.025, 4: 0.012}


@dataclass
class World:
    bills: list = field(default_factory=list)  # bill_no, sent, received, test_day, insurer, site, test, billed, addition
    answers: list = field(default_factory=list)  # answer_id, bill_no, arrived, decided, kind, billed, allowed, paid
    reductions: list = field(default_factory=list)  # answer_id, grp, reason, amount
    truth: dict = field(default_factory=dict)

    def bill(self, bill_no, sent, test_day, insurer, site, test, addition):
        self.bills.append((bill_no, sent.isoformat(), (sent + DAY).isoformat(), test_day.isoformat(), insurer, site, test,
                           PRICES[test] * 22 // 10, addition))

    def answer(self, bill_no, decided, arrived, billed, allowed, paid, cuts, kind="answer"):
        answer_id = len(self.answers) + 1
        self.answers.append((answer_id, bill_no, arrived.isoformat(), decided.isoformat(), kind, billed, allowed, paid))
        self.reductions.extend((answer_id, grp, reason, amount) for grp, reason, amount in cuts)
        return answer_id


def paid_lines(rng, price):
    billed = price * 22 // 10
    allowed = round(price * rng.uniform(0.96, 1.04))
    share = round(allowed * rng.choice([0, 0, 0.1, 0.2]))
    cuts = [("CO", 45, billed - allowed)]
    if share:
        cuts.append(("PR", 2, share))
    return billed, allowed, allowed - share, cuts


def add_answers(world, rng, bill_no, received, test, reason, clean=False):
    """One bill's answers. Refusals take about a week, payments two to three."""
    price = PRICES[test]
    billed = price * 22 // 10
    delay = rng.randint(4, 11) if reason else rng.randint(12, 24)
    if not clean and rng.random() < 0.03:
        delay += rng.randint(8, 30)
    decided = received + delay * DAY
    arrived = decided + rng.randint(1, 2) * DAY
    if reason:
        world.answer(bill_no, decided, arrived, billed, 0, 0, [("CO", reason, billed)])
        return
    if not clean and rng.random() < 0.02:
        # the patient's share takes the whole agreed price: paid nothing, and still no refusal
        world.answer(bill_no, decided, arrived, billed, price, 0, [("CO", 45, billed - price), ("PR", 1, price)])
        return
    billed, allowed, paid, cuts = paid_lines(rng, price)
    if not clean and rng.random() < 0.002:
        paid += 500  # a line that does not add up
    world.answer(bill_no, decided, arrived, billed, allowed, paid, cuts)
    if not clean and rng.random() < 0.01:
        back = arrived + rng.randint(8, 30) * DAY
        world.answer(bill_no, back - DAY, back, billed, allowed, paid, cuts, kind="reversal")
        again = back + rng.randint(2, 9) * DAY
        world.answer(bill_no, again - DAY, again, billed, allowed, paid, cuts)


def generate(seed, volumes, *, insurers=INSURERS, change=None, fault=None, newsite=None, often=None, base=None, extra=()):
    """volumes: {(insurer, test): bills a week}.

    change: insurer, test, start, rate, reason, by ("test" or "decision")
    fault: site, start, mode ("addition": the site drops the code addition; "coding": every site's
           bills are refused for reason 4 by three insurers)
    newsite: site, start, test, per_day (a site joins and sends many bills of one test)
    often: test, rate (a test that every insurer has always refused often)
    extra: (insurer, test, site, test_day, reason) bills with a fixed outcome
    """
    rng = random.Random(seed)
    world = World()
    base = base or BASE_REFUSAL
    old_sites = [s for s in SITES if not newsite or s != newsite["site"]]
    share = {s: w for s, w in zip(SITES, [1.2, 1.1, 1.0, 0.9, 0.8], strict=True)}
    rows = []
    day = FIRST_DAY
    while day <= LAST_DAY:
        for (insurer, test), per_week in volumes.items():
            count = int(per_week / 7) + (rng.random() < per_week / 7 % 1)
            for _ in range(count):
                site = rng.choices(old_sites, [share[s] for s in old_sites])[0]
                rows.append((day, insurer, site, test, None))
        if newsite and day >= newsite["start"]:
            for insurer in insurers:
                if rng.random() < newsite["per_day"]:
                    rows.append((day, insurer, newsite["site"], newsite["test"], None))
        day += DAY
    rows.extend((test_day, insurer, site, test, ("fixed", reason)) for insurer, test, site, test_day, reason in extra)
    rows.sort(key=lambda r: r[0])
    for number, (test_day, insurer, site, test, fixed) in enumerate(rows, 1):
        bill_no = f"B-{number:06d}"
        sent = test_day + rng.randint(1, 4) * DAY
        received = sent + DAY
        addition = ADDITION if test in ADDITION_TESTS else ""
        dropped = bool(fault and fault["mode"] == "addition" and site == fault["site"] and test_day >= fault["start"]
                       and test in ADDITION_TESTS)
        if dropped:
            addition = ""
        reason = None
        if fixed:
            reason = fixed[1]
        else:
            roll, edge = rng.random(), 0.0
            for code, rate in base.items():
                edge += rate
                if roll < edge:
                    reason = code
                    break
            if often and test == often["test"] and rng.random() < often["rate"]:
                reason = 50
            if dropped and insurer in CHECKS_ADDITION and rng.random() < 0.85:
                reason = 4
            if (fault and fault["mode"] == "coding" and insurer in fault["insurers"] and test in fault["tests"]
                    and test_day >= fault["start"] and rng.random() < fault["rate"]):
                reason = 4
            if change and (insurer, test) == (change["insurer"], change["test"]):
                # a rule on the day of the decision catches bills decided after it, whenever the test was done
                when = test_day if change["by"] == "test" else received + 7 * DAY
                if when >= change["start"] and rng.random() < change["rate"]:
                    reason = change["reason"]
        world.bill(bill_no, sent, test_day, insurer, site, test, addition)
        add_answers(world, rng, bill_no, received, test, reason, clean=bool(fixed))
        if not fixed and rng.random() < 0.01:
            again = sent + rng.randint(5, 25) * DAY
            world.bill(bill_no, again, test_day, insurer, site, test, addition)
    world.truth = {"change": change, "fault": fault, "newsite": newsite}
    return world


def page_world():
    """The half year the page shows: one insurer change, one fault of our own, one small scare."""
    rng = random.Random(20270104)
    volumes = {(i, code): rng.uniform(2.8, 4.6) for i in INSURERS for code, _, _, _ in TESTS}
    volumes[("Harbor Mutual", "T-118")] = 16.0
    for insurer in CHECKS_ADDITION:
        for code in ADDITION_TESTS:
            volumes[(insurer, code)] = 6.5
    vitamin = ("Lantern Row", "T-412")
    del volumes[vitamin]
    extra = []
    for count, refused, first, last in ((41, 3, date(2026, 7, 2), date(2026, 11, 17)),
                                        (14, 5, date(2026, 11, 20), date(2026, 12, 13))):
        bad = set(rng.sample(range(count), refused))
        for i in range(count):
            test_day = first + timedelta(days=round(i * (last - first).days / (count - 1)))
            extra.append((*vitamin, SITES[i % 5], test_day, 50 if i in bad else None))
    return generate(
        4117, volumes, extra=extra,
        change={"insurer": "Harbor Mutual", "test": "T-118", "start": date(2026, 10, 19), "rate": 0.86, "reason": 197, "by": "test"},
        fault={"mode": "addition", "site": "Millbrook", "start": date(2026, 11, 9)},
    )
