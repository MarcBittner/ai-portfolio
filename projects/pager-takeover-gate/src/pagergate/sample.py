"""The invented quarter: six services, 13 weeks of one-minute metrics and 12 incidents. Same seed, same quarter."""
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import numpy as np

from .data import Dataset, Incident, Series

START = datetime(2026, 7, 6)
MINUTES = 13 * 7 * 1440
FILES = Path(__file__).parent / "sample"

SERVICES = [
    {"name": "med-pass", "about": "Records every dose at the bedside", "tier": 1, "team": "Care records", "hours": 9},
    {"name": "charting-api", "about": "Notes, vitals and assessments", "tier": 1, "team": "Care records", "hours": 11},
    {"name": "pharmacy-interface", "about": "Files new pharmacy orders", "tier": 1, "team": "Integrations", "hours": 6},
    {"name": "shift-scheduler", "about": "Builds and publishes the staff schedule", "tier": 2, "team": "Workforce", "hours": 8},
    {"name": "time-clock", "about": "Punches from wall tablets", "tier": 2, "team": "Workforce", "hours": 4},
    {"name": "dev-environments", "about": "Branch environments and build runners", "tier": 3, "team": "Platform",
     "hours": 12},
]
ROSTER = {"sre": 2, "borrowed": 2, "hours": 24, "nights_per_month": 1, "goal": "hours"}


def at(text: str) -> int:
    return int((datetime.fromisoformat(f"2026-{text}") - START).total_seconds() // 60)


# id, service, start, end, reported by, reported at, summary
INCIDENTS = [
    ("INC-2107", "med-pass", "07-21 07:58", "07-21 08:50", "community", "07-21 08:39",
     "One site group could not save doses during the morning pass"),
    ("INC-2111", "charting-api", "07-28 16:40", "07-28 17:05", "monitor", "07-28 16:42",
     "A release broke vitals entry until it was rolled back"),
    ("INC-2114", "time-clock", "07-30 06:52", "07-30 07:20", "monitor", "07-30 06:55",
     "Punches refused after a certificate expired"),
    ("INC-2118", "pharmacy-interface", "08-03 13:12", "08-03 15:02", "community", "08-03 14:20",
     "The worker hung on one message and new orders stopped"),
    ("INC-2125", "shift-scheduler", "08-11 05:40", "08-11 07:30", "community", "08-11 06:50",
     "The published schedule did not reach staff phones"),
    ("INC-2131", "med-pass", "08-19 20:04", "08-19 20:31", "monitor", "08-19 20:08",
     "Database failover, most saves failed"),
    ("INC-2136", "time-clock", "08-27 14:48", "08-27 15:25", "monitor", "08-27 14:51",
     "Punches rejected after a schema change"),
    ("INC-2139", "charting-api", "09-01 09:15", "09-01 10:05", "monitor", "09-01 09:17",
     "SQL Server ran out of connections"),
    ("INC-2146", "dev-environments", "09-08 10:10", "09-08 12:40", "monitor", "09-08 10:31",
     "Build runners stuck, no branch could deploy"),
    ("INC-2149", "shift-scheduler", "09-09 14:05", "09-09 14:50", "community", "09-09 14:33",
     "Schedule page froze for managers"),
    ("INC-2152", "med-pass", "09-15 06:32", "09-15 07:44", "community", "09-15 07:09",
     "Each dose took ten seconds to save"),
    ("INC-2160", "pharmacy-interface", "09-24 10:20", "09-24 10:55", "monitor", "09-24 10:27",
     "The pharmacy partner answered slowly"),
]


def _day(peaks, base, height, width=70):
    """Requests per minute over one day: a night floor and a hump at each busy hour."""
    m = np.arange(1440)
    line = np.full(1440, float(base))
    for hour in peaks:
        line += height * np.exp(-(((m - hour * 60) / width) ** 2))
    return np.tile(line, MINUTES // 1440)


def _nights(rng, share, first_hour, last_hour, weeknights=False):
    """Start minutes on a random share of nights."""
    for day in range(MINUTES // 1440):
        if rng.random() < share and not (weeknights and day % 7 >= 5):
            yield day * 1440 + int(rng.integers(first_hour * 60, last_hour * 60))


@lru_cache(maxsize=1)
def dataset() -> Dataset:
    rng = np.random.default_rng(20260706)
    out = []

    def add(metric, values, kind="gauge", **tags):
        out.append(Series(metric, tags, np.asarray(values, dtype=np.float32), kind))

    def during(line, incident, value):
        _, _, start, end, *_ = next(i for i in INCIDENTS if i[0] == incident)
        line[at(start):at(end)] = value(at(end) - at(start)) if callable(value) else value

    # med-pass: four site groups. The smallest is 5 % of the traffic, so its outage hides in the total.
    share = {"north": 0.42, "south": 0.31, "east": 0.22, "west": 0.05}
    traffic = _day((8, 12, 17, 20.3), 3, 190)
    retries = list(_nights(rng, 0.3, 1, 5))
    for site, part in share.items():
        hits = rng.poisson(traffic * part).astype(float)
        errors = rng.binomial(hits.astype(int), 0.004).astype(float)
        for t in retries:
            # A tablet that was offline replays its evening at night: a few rejects among very few requests.
            if site == "north":
                errors[t:t + 3] += 1
                hits[t:t + 3] += 1
        if site == "west":
            during(errors, "INC-2107", lambda n, h=hits: h[at("07-21 07:58"):at("07-21 07:58") + n])
        a, b = at("08-19 20:04"), at("08-19 20:31")
        errors[a:b] = rng.binomial(hits[a:b].astype(int), 0.6)
        add("trace.aspnet_core.request.hits", hits, "count", service="med-pass", site_group=site)
        add("trace.aspnet_core.request.errors", errors, "count", service="med-pass", site_group=site)
    p95 = 0.5 + 0.12 * rng.standard_normal(MINUTES).clip(-3, 3) + traffic / 900
    for t in _nights(rng, 0.35, 2, 4):
        p95[t:t + 25] = 4.2 + 0.4 * rng.standard_normal(25)  # the nightly backup, when nobody records doses
    during(p95, "INC-2152", lambda n: 9.6 + 0.8 * rng.standard_normal(n))
    add("aws.applicationelb.target_response_time.p95", p95, service="med-pass")
    running = np.full(MINUTES, 6.0)
    add("aws.ecs.service.running", running, service="med-pass")

    # charting-api
    traffic = _day((7.5, 11, 15, 19), 14, 260)
    hits = rng.poisson(traffic).astype(float)
    errors = rng.binomial(hits.astype(int), 0.003).astype(float)
    during(errors, "INC-2111", lambda n: hits[at("07-28 16:40"):at("07-28 16:40") + n] * 0.5)
    during(errors, "INC-2139", lambda n: hits[at("09-01 09:15"):at("09-01 09:15") + n] * 0.7)
    for t in _nights(rng, 0.05, 23, 24):
        errors[t:t + 8] += 6
    add("trace.aspnet_core.request.hits", hits, "count", service="charting-api")
    add("trace.aspnet_core.request.errors", errors, "count", service="charting-api")
    for n in range(6):
        conflicts = rng.binomial(1, 0.012, MINUTES).astype(float)
        add("charting.save.conflicts", conflicts, "count", service="charting-api", resident_id=f"R-{1042 + 131 * n}")
    connections = 60 + traffic / 4 + 4 * rng.standard_normal(MINUTES)
    during(connections, "INC-2139", 500)
    add("aws.rds.database_connections", connections, service="charting-api")

    # pharmacy-interface: when the worker hangs, its own metrics stop and only the queue knows.
    traffic = _day((9, 14, 18), 0.4, 5, 100)
    orders = rng.poisson(traffic).astype(float)
    lag = 22 + 6 * rng.standard_normal(MINUTES)
    age = 25 + 8 * np.abs(rng.standard_normal(MINUTES))
    for day in range(MINUTES // 1440):
        t = day * 1440 + 125 + int(rng.integers(0, 15))  # the nightly formulary load fills the queue
        bump = np.concatenate([np.linspace(30, 840, 20), np.linspace(840, 30, 15)])
        age[t:t + 35], lag[t:t + 35] = bump, bump * 0.45
    for t in _nights(rng, 0.4, 19, 21):
        lag[t:t + 3] = orders[t:t + 3] = np.nan  # releases
    during(lag, "INC-2118", np.nan)
    during(orders, "INC-2118", np.nan)
    during(age, "INC-2118", lambda n: 30 + 60 * np.arange(1, n + 1))
    during(lag, "INC-2160", lambda n: np.minimum(1900, 300 + 420 * np.arange(n)))
    during(age, "INC-2160", lambda n: np.minimum(1500, 200 + 60 * np.arange(n)))
    add("pharmacy.orders.filed", orders, "count", service="pharmacy-interface")
    add("pharmacy.orders.lag_seconds", lag, service="pharmacy-interface")
    add("aws.sqs.approximate_age_of_oldest_message", age, service="pharmacy-interface")

    # shift-scheduler
    traffic = _day((6.5, 14.5), 2, 45, 90)
    hits = rng.poisson(traffic).astype(float)
    errors = rng.binomial(hits.astype(int), 0.01).astype(float)
    during(errors, "INC-2125", lambda n: np.round(hits[at("08-11 05:40"):at("08-11 05:40") + n] * 0.8))
    cpu = 22 + traffic / 3 + 4 * rng.standard_normal(MINUTES)
    for day in range(MINUTES // 1440):
        if day % 7 < 5:
            t = day * 1440 + 150 + int(rng.integers(0, 20))  # the schedule is built at half past two
            cpu[t:t + 24] = 95 + 2 * rng.standard_normal(24)
    during(cpu, "INC-2149", lambda n: 97 + rng.standard_normal(n))
    seconds = 0.6 + 0.1 * rng.standard_normal(MINUTES)
    during(seconds, "INC-2149", lambda n: 14 + rng.standard_normal(n))
    add("trace.aspnet_core.request.hits", hits, "count", service="shift-scheduler")
    add("trace.aspnet_core.request.errors", errors, "count", service="shift-scheduler")
    add("aws.ecs.service.cpuutilization", cpu, service="shift-scheduler")
    add("aws.applicationelb.target_response_time.p95", seconds, service="shift-scheduler")

    # time-clock
    traffic = _day((6.9, 14.9, 22.9), 2, 60, 18)
    hits = rng.poisson(traffic).astype(float)
    errors = rng.binomial(hits.astype(int), 0.006).astype(float)
    during(errors, "INC-2114", lambda n: hits[at("07-30 06:52"):at("07-30 06:52") + n])
    during(errors, "INC-2136", lambda n: hits[at("08-27 14:48"):at("08-27 14:48") + n] * 0.6)
    running = np.full(MINUTES, 2.0)
    for text in ("07-17 03:10", "08-22 01:35", "09-18 04:05"):
        running[at(text):at(text) + 25] = 1  # a host was replaced at night
    add("trace.aspnet_core.request.hits", hits, "count", service="time-clock")
    add("trace.aspnet_core.request.errors", errors, "count", service="time-clock")
    add("aws.ecs.service.running", running, service="time-clock")

    # dev-environments
    free = np.clip(9 - _day((11, 15), 0, 5, 120) + rng.integers(-1, 2, MINUTES), 1, None)
    during(free, "INC-2146", 0)
    add("ci.runners.available", free, service="dev-environments")

    incidents = [Incident(i, s, at(a), at(b), by, at(r), text) for i, s, a, b, by, r, text in INCIDENTS]
    return Dataset(START, MINUTES, out, incidents)


def services() -> list[dict]:
    return [s | {"terraform": (FILES / f"{s['name']}.tf").read_text()} for s in SERVICES]
