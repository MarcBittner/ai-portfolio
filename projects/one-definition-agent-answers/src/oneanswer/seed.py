"""Made-up firms, people and attempts. A fixed random seed, so every start gives the same rows."""

import datetime as dt
import random

import polars as pl

FIRMS = {"bluefinch": ("Bluefinch Clinics", "America/Chicago"), "quillon": ("Quillon Savings", "America/New_York")}
COURSE = "yearly"
UTC = dt.UTC
NURSES = {"Northside": 62, "Riverside": 71, "Hillcrest": 44, "Harbour": 7}
BRANCH_STAFF = {"Uptown": 48, "Old Harbor": 39}
FIRST = ("Ada Bo Cleo Dov Edda Fen Gus Hale Ines Juno Kit Lio Mara Nils Oda Pim Quin Rhea Sol Tova Uli Vera "
         "Wim Xeno Yara Zev").split()
LAST = ("Ashgrove Birchall Copperly Dunmore Eastlake Fernsby Gorsewell Hollin Ivesdale Juniper Kettlewick Larkham "
        "Mossbury Netherby Oakridge Pellow Quarrie Rushford Sallow Thornby Umber Vale Wendle Yarrow").split()

ARRIVALS = (dt.datetime(2026, 12, 14, 2, 0, tzinfo=UTC), dt.datetime(2026, 12, 15, 2, 10, tzinfo=UTC))
THROUGH = (dt.date(2026, 12, 13), dt.date(2026, 12, 14))
NOW = dt.datetime(2026, 12, 15, 9, 0, tzinfo=UTC)


def _at(day: dt.date, hour: int, minute: int = 0) -> dt.datetime:
    return dt.datetime(day.year, day.month, day.day, hour, minute, tzinfo=UTC)


def _day(rng: random.Random, first: dt.date, last: dt.date) -> dt.date:
    return first + dt.timedelta(days=rng.randrange((last - first).days + 1))


class _World:
    def __init__(self) -> None:
        self.rng = random.Random(7)
        self.people: list[dict] = []
        self.attempts: list[dict] = []
        self.names = [f"{f} {last}" for f in FIRST for last in LAST]
        self.rng.shuffle(self.names)

    def person(self, firm: str, job: str, clinic: str, name: str | None = None) -> dict:
        p = {"staff_no": f"{firm[0].upper()}{len(self.people) + 1001}", "client_id": firm,
             "full_name": name or self.names.pop(), "job_title": job, "home_clinic": clinic, "second_clinic": None,
             "hired_on": _day(self.rng, dt.date(2015, 1, 1), dt.date(2025, 10, 1)), "left_on": None,
             "course_recorded_on": None}
        self.people.append(p)
        return p

    def attempt(self, p: dict, day: dt.date, score: int | None, last_page: bool = True, account: str = "a",
                hour: int | None = None) -> None:
        start = _at(day, self.rng.randrange(14, 21) if hour is None else hour, self.rng.randrange(40))
        end = start + dt.timedelta(minutes=self.rng.randrange(12, 19))
        self.attempts.append({
            "attempt_id": f"T{len(self.attempts) + 1:05d}", "account_id": f"{p['staff_no']}-{account}",
            "staff_no": p["staff_no"], "client_id": p["client_id"], "job_title": p["job_title"],
            "course_code": COURSE, "started_at": start, "last_page_at": end if last_page else None,
            "test_score": score, "tested_at": end + dt.timedelta(minutes=3) if score is not None else None})

    def passes(self, p: dict, day: dt.date, **kw) -> None:
        if self.rng.random() < 0.3:
            self.attempt(p, day, self.rng.randrange(45, 79), account=kw.get("account", "a"))
        self.attempt(p, day, self.rng.randrange(80, 101), **kw)

    def history(self, p: dict) -> None:
        rng, roll = self.rng, self.rng.random()
        if roll < 0.62:
            day = _day(rng, dt.date(2026, 1, 5), dt.date(2026, 12, 12))
            self.passes(p, day)
            if rng.random() < 0.1:
                self.passes(p, _day(rng, day, dt.date(2026, 12, 12)))
            if rng.random() < 0.6:
                p["course_recorded_on"] = min(day + dt.timedelta(days=rng.randrange(2, 30)), THROUGH[0])
        elif roll < 0.69:
            day = _day(rng, dt.date(2025, 12, 17), dt.date(2025, 12, 30))
            self.passes(p, day)
            if rng.random() < 0.5:
                p["course_recorded_on"] = dt.date(2026, 1, rng.randrange(5, 20))
        elif roll < 0.80:
            day = _day(rng, dt.date(2026, 1, 5), dt.date(2026, 12, 12))
            self.attempt(p, day, rng.randrange(30, 79) if rng.random() < 0.5 else None)
        elif roll < 0.86:
            self.attempt(p, _day(rng, dt.date(2026, 1, 5), dt.date(2026, 12, 12)), None, last_page=False)


def _build() -> _World:
    w = _World()
    for clinic, size in NURSES.items():
        for _ in range(size):
            w.person("bluefinch", "nurse", clinic)
    nurses = list(w.people)
    for p in nurses:
        w.history(p)
    for p in w.rng.sample([p for p in nurses if p["home_clinic"] != "Harbour"], 12):
        p["second_clinic"] = w.rng.choice([c for c in NURSES if c not in (p["home_clinic"], "Harbour")])
    for _ in range(8):
        p = w.person("bluefinch", "nurse", w.rng.choice(list(NURSES)))
        p["left_on"] = _day(w.rng, dt.date(2026, 3, 1), dt.date(2026, 10, 1))
        w.passes(p, _day(w.rng, dt.date(2026, 1, 5), dt.date(2026, 2, 20)))
    for _ in range(30):
        w.history(w.person("bluefinch", w.rng.choice(["porter", "receptionist"]), w.rng.choice(list(NURSES))))
    taken = [p["full_name"] for p in nurses[:6]]
    for clinic, size in BRANCH_STAFF.items():
        for _ in range(size):
            name = taken.pop() if taken else None
            w.history(w.person("quillon", w.rng.choice(["teller", "adviser"]), clinic, name))

    first, second, third, fourth, fifth = nurses[3], nurses[70], nurses[140], nurses[9], nurses[100]
    for p in (first, second, third, fourth, fifth):
        w.attempts = [a for a in w.attempts if a["staff_no"] != p["staff_no"]]
        p["course_recorded_on"] = None
    # One person with two logins, passed once on each.
    w.attempt(first, dt.date(2026, 3, 3), 88)
    w.attempt(first, dt.date(2026, 9, 8), 91, account="b")
    # New Year's Eve in the clinic's time zone, already 1 January in UTC.
    for p in (second, third):
        w.attempt(p, dt.date(2026, 1, 1), 84, hour=2)
    # Finished on the last day counted, so only tonight's load has them.
    for p in (fourth, fifth):
        w.attempt(p, THROUGH[1], 93)
    return w


LMS_SCHEMA = {"attempt_id": pl.String, "account_id": pl.String, "staff_no": pl.String, "client_id": pl.String,
              "job_title": pl.String, "course_code": pl.String, "started_at": pl.Datetime("us", "UTC"),
              "last_page_at": pl.Datetime("us", "UTC"), "test_score": pl.Int64,
              "tested_at": pl.Datetime("us", "UTC")}
HR_SCHEMA = {"staff_no": pl.String, "client_id": pl.String, "full_name": pl.String, "job_title": pl.String,
             "home_clinic": pl.String, "second_clinic": pl.String, "hired_on": pl.Date, "left_on": pl.Date,
             "course_recorded_on": pl.Date}
# An old export nobody described: agency staff, with columns whose meaning is not written down.
OLD_EXPORT = pl.DataFrame({"c1": ["88-1", "88-2", "91-7"], "c2": ["RN", "RN", "EN"], "st": [1, 2, 1],
                           "dt2": ["03/04/26", "11/02/26", "07/07/26"]})


def loads(kind: str) -> list[tuple[pl.DataFrame, pl.DataFrame]]:
    """Yesterday's load and tonight's, as (learning system, personnel system)."""
    world = _build()
    out = []
    for through in THROUGH:
        lms = pl.DataFrame([a for a in world.attempts if a["started_at"].date() <= through + dt.timedelta(days=1)
                            and (a["tested_at"] or a["started_at"]) < _at(through + dt.timedelta(days=1), 5)],
                           schema=LMS_SCHEMA)
        hr = pl.DataFrame(world.people, schema=HR_SCHEMA)
        out.append((lms, hr))
    lms, hr = out[1]
    if kind == "renamed":
        lms = lms.rename({"last_page_at": "last_screen_at"})
    elif kind == "empty_ids":
        lms = lms.with_columns(pl.when(pl.int_range(pl.len()) % 25 == 0).then(None).otherwise("staff_no")
                               .alias("staff_no"))
    out[1] = (lms, hr)
    return out
