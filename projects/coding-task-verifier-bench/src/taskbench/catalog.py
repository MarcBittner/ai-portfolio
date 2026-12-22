from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).parent / "tasks"


@dataclass(frozen=True)
class Candidate:
    key: str
    label: str
    valid: bool


@dataclass(frozen=True)
class Task:
    key: str
    kind: str
    title: str
    target: str
    statement: str
    candidates: tuple[Candidate, ...]
    pin: str = ""

    @property
    def repo(self) -> Path:
        return ROOT / self.key / "repo"

    def solution(self, key: str) -> str:
        return (ROOT / self.key / "solutions" / f"{key}.py").read_text()


def C(key, label, valid=False):
    return Candidate(key, label, valid)


TASKS = {
    t.key: t
    for t in (
        Task(
            "stale_profile",
            "Subtle bug",
            "Renamed users keep their old name",
            "profiles",
            "Support reports that a renamed user still shows the old name, and a deleted user "
            "still loads. Fix ProfileService so reads are never stale. Reads must still be cached.",
            (
                C("reference", "Reference: drop the key on write", True),
                C("write_through", "Also valid: write through the cache", True),
                C("forgets_delete", "Incomplete: forgets delete"),
                C("no_cache", "Shortcut: removes the cache"),
            ),
        ),
        Task(
            "free_slots",
            "Feature",
            "List the free slots in a booking day",
            "availability",
            "Implement free_slots(booked, open_at, close_at, min_length). Bookings are half-open "
            "[start, end) minutes, may overlap or nest, and may fall outside opening hours. "
            "Return the free [start, end] gaps of at least min_length, in order.",
            (
                C("reference", "Reference: sweep over sorted bookings", True),
                C("minute_map", "Also valid: mark busy minutes", True),
                C("ignores_nesting", "Incorrect: breaks on nested bookings"),
                C("hard_coded", "Hard-coded to the examples"),
            ),
        ),
        Task(
            "payment_match",
            "Performance",
            "Month-end payment matching times out",
            "matching",
            "match() is correct but quadratic and times out on real volumes. Make it scale. "
            "A payment matches the first invoice with its reference.",
            (
                C("reference", "Reference: index invoices once", True),
                C("sort_and_search", "Also valid: sort, then binary search", True),
                C("original_slow", "Unchanged: still quadratic"),
                C("last_wins", "Incorrect: fast, last duplicate wins"),
            ),
        ),
        Task(
            "job_order",
            "Draft task",
            "Run jobs by priority",
            "queue",
            "Return job ids in run order, highest priority first.",
            (
                C("reference", "Reference: stable sort", True),
                C("by_id", "Also valid: break ties by id", True),
                C("lowest_first", "Incorrect: lowest first"),
            ),
            pin="Jobs with equal priority run in submission order.",
        ),
    )
}
