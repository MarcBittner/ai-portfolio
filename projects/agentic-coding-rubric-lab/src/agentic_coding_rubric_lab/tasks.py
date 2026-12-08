"""Benchmark tasks: spec, starter code, a reference, a plausible buggy version, visible tests,
hand-written hidden edge cases and a seeded generator for fresh inputs."""
from __future__ import annotations

import random
from dataclasses import dataclass, field

FAMILIES = {
    "parsing": "String parsing",
    "algorithms": "Algorithms",
    "bugfix": "Bug fix in existing code",
}


@dataclass(frozen=True)
class Task:
    id: str
    family: str
    fn: str
    title: str
    spec: str
    reference: str
    buggy: str
    visible: list[tuple]
    edges: list[tuple]
    gen: object
    starter: str = ""
    notes: str = ""
    extra: dict = field(default_factory=dict)


def _gen_slug(r: random.Random):
    words = ["Deploy", "release", "v2", "Rollback", "API", "cache", "Zero", "downtime", "blue", "green"]
    seps = [" ", " ", "-", "_", " ", "-", " - ", ", "]
    s = r.choice(seps).join(r.choice(words) for _ in range(r.randint(1, 4)))
    if r.random() < 0.12:
        s = "  " + s + " !"
    return (s,)


def _gen_dur(r: random.Random):
    if r.random() < 0.15:
        return (r.choice(["", "5", "h", "1x2y", "3m 4s", "-5s", "1.5h"]),)
    parts = []
    for u in "dhms":
        if r.random() < (0.3 if u == "d" else 0.5):
            parts.append(f"{r.randint(1, 99)}{u}")
    return ("".join(parts) or "7s",)


def _ver(r: random.Random, pre_p: float) -> str:
    v = f"{r.randint(0, 2)}.{r.randint(0, 11)}.{r.randint(0, 3)}"
    if r.random() < pre_p:
        v += "-" + r.choice(["alpha", "beta.2", "beta.11", "rc.1", "1", "alpha.1"])
    if r.random() < 0.15:
        v += "+build" + str(r.randint(1, 9))
    return v


def _gen_semver(r: random.Random):
    a = _ver(r, 0.4)
    b = a.split("-")[0].split("+")[0] if r.random() < 0.5 else _ver(r, 0.4)
    if r.random() < 0.25:
        b = a.split("+")[0] + "+other"
    return (a, b)


def _gen_intervals(r: random.Random):
    n = r.randint(0, 6)
    starts = [r.randint(0, 12) for _ in range(n)]
    return ([[a, a + r.randint(0, 3)] for a in starts],)


def _gen_rate(r: random.Random):
    now = r.randint(50, 60)
    window = r.randint(3, 10)
    ts = sorted(r.randint(now - 2 * window, now + 1) for _ in range(r.randint(0, 6)))
    return (ts, r.randint(1, 4), window, now)


def _gen_avg(r: random.Random):
    return ([r.randint(0, 20) for _ in range(r.randint(0, 8))], r.randint(0, 4))


TASKS: list[Task] = [
    Task(
        id="slugify", family="parsing", fn="slugify", title="Slugify a title",
        spec="slugify(text) -> str. Lowercase the text, replace every run of characters outside a-z0-9 with a "
        "single hyphen, and strip hyphens from both ends.",
        reference='''import re


def slugify(text: str) -> str:
    """Lowercase, collapse non-alphanumeric runs to one hyphen, trim hyphens."""
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
''',
        buggy='''import re


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "-", text.lower())
''',
        visible=[("Hello World",), ("Release 2.0 Notes",), ("already-slugged",), ("Zero Downtime Deploys",)],
        edges=[("",), ("  padded  ",), ("a--b",), ("---",), ("A_B C",), ("Ünï",), ("x" * 40,), ("1 2 3",)],
        gen=_gen_slug,
    ),
    Task(
        id="parse_duration", family="parsing", fn="parse_duration", title="Parse a duration string",
        spec="parse_duration(text) -> int. Seconds in strings made of number+unit parts with units d, h, m, s "
        "(for example '1h30m' or '2d4h5s'). Raise ValueError for anything else, including the empty string.",
        reference='''import re

UNITS = {"d": 86400, "h": 3600, "m": 60, "s": 1}


def parse_duration(text: str) -> int:
    """Seconds in strings like '1h30m'; ValueError when malformed."""
    s = text.strip().lower()
    if not re.fullmatch(r"(\\d+[dhms])+", s):
        raise ValueError(text)
    return sum(int(n) * UNITS[u] for n, u in re.findall(r"(\\d+)([dhms])", s))
''',
        buggy='''import re

UNITS = {"h": 3600, "m": 60, "s": 1}


def parse_duration(text: str) -> int:
    s = text.strip().lower()
    if not re.fullmatch(r"(\\d+[hms])+", s):
        raise ValueError(text)
    return sum(int(n) * UNITS[u] for n, u in re.findall(r"(\\d+)([hms])", s))
''',
        visible=[("1h30m",), ("45s",), ("90m",), ("bogus",)],
        edges=[("",), ("2d",), ("1d1h1m1s",), ("0s",), ("5",), ("3m 4s",), (" 10M ",), ("1h1h",)],
        gen=_gen_dur,
    ),
    Task(
        id="semver_compare", family="algorithms", fn="semver_compare", title="Compare semantic versions",
        spec="semver_compare(a, b) -> int. Return -1, 0 or 1 by semantic-versioning precedence: compare "
        "major.minor.patch numerically; a version with a prerelease tag is lower than the same version without "
        "one; prerelease identifiers compare dot by dot, numeric ones numerically and below alphanumeric ones, "
        "and a shorter list is lower; build metadata (+...) is ignored.",
        reference='''def _key(v: str):
    core, _, pre = v.split("+")[0].partition("-")
    nums = tuple(int(x) for x in core.split("."))
    ids = [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split(".")] if pre else None
    return nums, ids


def semver_compare(a: str, b: str) -> int:
    """-1, 0 or 1 following semver 2.0 precedence; build metadata ignored."""
    (na, ia), (nb, ib) = _key(a), _key(b)
    if na != nb:
        return -1 if na < nb else 1
    if ia == ib:
        return 0
    if ia is None:
        return 1
    if ib is None:
        return -1
    return -1 if ia < ib else 1
''',
        buggy='''def semver_compare(a: str, b: str) -> int:
    pa = tuple(int(x) for x in a.split("+")[0].split("-")[0].split("."))
    pb = tuple(int(x) for x in b.split("+")[0].split("-")[0].split("."))
    return (pa > pb) - (pa < pb)
''',
        visible=[("1.2.3", "1.2.4"), ("1.10.0", "1.9.0"), ("2.0.0", "2.0.0"), ("0.9.1", "1.0.0")],
        edges=[("1.0.0-alpha", "1.0.0"), ("1.0.0-alpha", "1.0.0-beta"), ("1.0.0-alpha.1", "1.0.0-alpha"),
               ("1.0.0-beta.2", "1.0.0-beta.11"), ("1.0.0-1", "1.0.0-alpha"), ("1.0.0+a", "1.0.0+b"),
               ("1.0.0-rc.1", "1.0.0-rc.1+x"), ("10.0.0", "9.99.99")],
        gen=_gen_semver,
    ),
    Task(
        id="merge_intervals", family="algorithms", fn="merge_intervals", title="Merge overlapping intervals",
        spec="merge_intervals(intervals) -> list[list[int]]. Merge overlapping or touching [start, end] "
        "intervals (inputs may be unsorted) and return them sorted by start.",
        reference='''def merge_intervals(intervals: list[list[int]]) -> list[list[int]]:
    """Merge overlapping or touching intervals, sorted by start."""
    out: list[list[int]] = []
    for a, b in sorted(intervals):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out
''',
        buggy='''def merge_intervals(intervals: list[list[int]]) -> list[list[int]]:
    out: list[list[int]] = []
    for a, b in sorted(intervals):
        if out and a < out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out
''',
        visible=[([[1, 3], [2, 6], [8, 10]],), ([[1, 2], [5, 7]],), ([[1, 10], [2, 3]],), ([[4, 8], [1, 5]],)],
        edges=[([],), ([[1, 4], [4, 5]],), ([[5, 6], [1, 2], [2, 3]],), ([[1, 1]],), ([[1, 2], [1, 2]],),
               ([[0, 0], [0, 1]],), ([[3, 5], [1, 2], [4, 9]],), ([[7, 7], [7, 7], [8, 8]],)],
        gen=_gen_intervals,
    ),
    Task(
        id="rate_limit_allowed", family="bugfix", fn="rate_limit_allowed", title="Fix a sliding-window rate limiter",
        spec="rate_limit_allowed(timestamps, limit, window, now) -> bool. A request is allowed when fewer than "
        "`limit` earlier requests fall in the half-open window (now - window, now]. Timestamps after `now` do "
        "not count. The starter below is wrong at the window boundary and for future timestamps: fix it.",
        reference='''def rate_limit_allowed(timestamps: list[int], limit: int, window: int, now: int) -> bool:
    """True when fewer than `limit` requests fall in (now - window, now]."""
    return sum(1 for t in timestamps if 0 <= now - t < window) < limit
''',
        buggy='''def rate_limit_allowed(timestamps: list[int], limit: int, window: int, now: int) -> bool:
    """True when fewer than `limit` requests fall in the window."""
    return len([t for t in timestamps if now - t <= window]) < limit
''',
        visible=[([1, 2, 3], 5, 10, 4), ([1, 2, 3, 4, 5], 5, 10, 6), ([1, 2], 2, 3, 3), ([], 1, 5, 9)],
        edges=[([1], 1, 5, 6), ([1], 1, 5, 5), ([5, 6], 2, 3, 6), ([10], 1, 5, 9), ([0, 0, 0], 3, 1, 0),
               ([4, 5], 3, 2, 6), ([], 0, 5, 5), ([9], 1, 10, 8)],
        gen=_gen_rate,
    ),
    Task(
        id="moving_average", family="bugfix", fn="moving_average", title="Fix a moving average",
        spec="moving_average(xs, k) -> list[float]. The mean of every full window of k consecutive values, "
        "rounded to 4 decimals; [] when k < 1 or there are fewer than k values. The starter drops a case: fix it.",
        reference='''def moving_average(xs: list[int], k: int) -> list[float]:
    """Mean of each full window of k values; [] if k < 1 or too few values."""
    if k < 1 or len(xs) < k:
        return []
    total = sum(xs[:k])
    out = [round(total / k, 4)]
    for i in range(k, len(xs)):
        total += xs[i] - xs[i - k]
        out.append(round(total / k, 4))
    return out
''',
        buggy='''def moving_average(xs: list[int], k: int) -> list[float]:
    """Mean of each full window of k values; [] if k < 1 or too few values."""
    if k < 1 or len(xs) <= k:
        return []
    total = sum(xs[:k])
    out = [round(total / k, 4)]
    for i in range(k, len(xs)):
        total += xs[i] - xs[i - k]
        out.append(round(total / k, 4))
    return out
''',
        visible=[([1, 2, 3, 4], 2), ([10, 20, 30, 40, 50], 3), ([5, 5, 5], 1), ([1, 2], 4)],
        edges=[([1, 2, 3], 3), ([4], 1), ([], 1), ([1, 2, 3], 0), ([2, 4], 2), ([0, 0, 0, 0], 4),
               ([1, 2, 3, 4], 1), ([7, 1], 2)],
        gen=_gen_avg,
    ),
]

for _t in TASKS:
    if _t.family == "bugfix":
        object.__setattr__(_t, "starter", _t.buggy)

BY_ID = {t.id: t for t in TASKS}


def fresh_inputs(task: Task, seed: int, n: int = 40) -> list[tuple]:
    r = random.Random(f"{task.id}:{seed}")
    return [task.gen(r) for _ in range(n)]
