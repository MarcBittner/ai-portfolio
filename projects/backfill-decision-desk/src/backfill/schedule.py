"""One repair warehouse, one job after another, around the nightly load."""

from bisect import insort
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

SIZES = {"XS": ("X-Small", 1), "S": ("Small", 2), "M": ("Medium", 4), "L": ("Large", 8), "XL": ("X-Large", 16)}


@dataclass
class Part:
    start: datetime
    end: datetime
    units: int


@dataclass
class Job:
    name: str
    minutes: float
    needs: list[str]
    due: datetime | None
    fixed: float = 0
    units: int = 0  # days it can be split into; 0 means it runs in one piece
    parts: list[Part] = field(default_factory=list)
    too_long: bool = False

    @property
    def start(self) -> datetime:
        return self.parts[0].start

    @property
    def end(self) -> datetime:
        return self.parts[-1].end


def run_minutes(fixed: float, scan: float, size: str, speedup: float) -> float:
    step = list(SIZES).index(size) - list(SIZES).index("S")
    return fixed + scan / speedup**step


def credits(minutes: float, size: str) -> float:
    return minutes / 60 * SIZES[size][1]


def _clock(day: datetime, text: str) -> datetime:
    return datetime.combine(day.date(), time.fromisoformat(text))


def _room(now: datetime, night: tuple[str, str]) -> tuple[float, datetime]:
    """Minutes until the next nightly load starts (0 while one runs), and when that load ends."""
    for offset in (-1, 0, 1):
        day = now + timedelta(days=offset)
        lo, hi = _clock(day, night[0]), _clock(day, night[1])
        if hi <= lo:
            hi += timedelta(days=1)
        if now < hi:
            return max(0.0, (lo - now).total_seconds() / 60), hi
    raise AssertionError("a nightly load always follows")


def schedule(jobs: list[Job], start: datetime, night: tuple[str, str]) -> list[Job]:
    """Earliest deadline first. A job inherits the deadline of whatever waits for it."""
    by_name = {j.name: j for j in jobs}
    urgent = {j.name: j.due or datetime.max for j in jobs}
    changed = True
    while changed:
        changed = False
        for j in reversed(jobs):
            for need in j.needs:
                if urgent[j.name] != datetime.max and urgent[j.name] - timedelta(minutes=j.minutes) < urgent[need]:
                    urgent[need] = urgent[j.name] - timedelta(minutes=j.minutes)
                    changed = True
    lo, hi = _clock(start, night[0]), _clock(start, night[1])
    if hi <= lo:
        hi += timedelta(days=1)
    gap = 24 * 60 - (hi - lo).total_seconds() / 60

    order, now = [], start
    place = {j.name: i for i, j in enumerate(jobs)}
    left = {j.name: j.units for j in jobs}
    each = {j.name: (j.minutes - j.fixed) / j.units if j.units else 0 for j in jobs}
    open_needs = {j.name: set(j.needs) for j in jobs}
    users: dict[str, list[str]] = {j.name: [] for j in jobs}
    for j in jobs:
        for need in open_needs[j.name]:
            users[need].append(j.name)

    def key(name: str):
        return urgent[name], place[name]

    ready = sorted((n for n, needs in open_needs.items() if not needs), key=key)

    def next_part(room: float) -> tuple[Job, int, float] | None:
        for j in (by_name[n] for n in ready):
            if not j.units:
                if j.minutes <= room or (j.minutes > gap and room > 0):
                    return j, 0, j.minutes
                continue
            units = left[j.name] if not each[j.name] else min(left[j.name], int((room - j.fixed) / each[j.name] + 1e-9))
            if room > 0 and units >= 1 and j.fixed <= room:
                return j, units, j.fixed + units * each[j.name]
            if room > 0 and j.fixed + each[j.name] > gap:
                return j, left[j.name], j.fixed + left[j.name] * each[j.name]
        return None

    while ready:
        room, night_ends = _room(now, night)
        found = next_part(room)
        if found is None:
            now = night_ends
            continue
        job, units, minutes = found
        job.too_long = job.too_long or minutes > gap
        if not job.parts:
            order.append(job)
        job.parts.append(Part(now, now + timedelta(minutes=minutes), units))
        now = job.parts[-1].end
        left[job.name] -= units
        if left[job.name] <= 0:
            job.minutes = sum((p.end - p.start).total_seconds() for p in job.parts) / 60
            ready.remove(job.name)
            for user in users[job.name]:
                open_needs[user].discard(job.name)
                if not open_needs[user]:
                    insort(ready, user, key=key)
    return order


def loaded_through(at: datetime, night: tuple[str, str]) -> date:
    """The newest day in the tables: each nightly load adds the day before it ends."""
    end = _clock(at, night[1])
    return (end if end <= at else end - timedelta(days=1)).date() - timedelta(days=1)
