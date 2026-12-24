"""Reads the test ledger and says, by line, what is wrong with it."""
import csv
import io
import math
from dataclasses import dataclass
from datetime import date

COLUMNS = ["test_id", "ended", "store", "vertical", "play", "source", "shared", "planned_visitors",
           "visitors_a", "orders_a", "visitors_b", "orders_b"]
COUNTS = COLUMNS[7:]
MAX_ROWS = 200


class LedgerError(ValueError):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


@dataclass
class Test:
    __test__ = False
    test_id: str
    ended: date
    store: str
    vertical: str
    play: str
    source: str
    shared: bool
    planned_visitors: int
    visitors_a: int
    orders_a: int
    visitors_b: int
    orders_b: int

    @property
    def readable(self) -> bool:
        return self.orders_a > 0 and self.orders_b > 0

    @property
    def y(self) -> float:
        """Log of the conversion ratio, version B over version A."""
        return math.log((self.orders_b / self.visitors_b) / (self.orders_a / self.visitors_a))

    @property
    def v(self) -> float:
        """Sampling variance of y (delta method)."""
        return ((1 - self.orders_a / self.visitors_a) / self.orders_a
                + (1 - self.orders_b / self.visitors_b) / self.orders_b)


def parse(text: str) -> list[Test]:
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff").strip()))
    names = [(n or "").strip().lower() for n in reader.fieldnames or []]
    missing = [c for c in COLUMNS if c not in names]
    if missing:
        raise LedgerError([f"Missing column{'s' if len(missing) > 1 else ''} in the first line: {', '.join(missing)}"])
    reader.fieldnames = names
    problems: list[str] = []
    tests: list[Test] = []
    ids: dict[str, int] = {}
    verticals: dict[str, tuple[str, int]] = {}
    try:
        rows = [(reader.line_num, r) for r in reader]
    except csv.Error as e:
        raise LedgerError([f"This is not a readable CSV: {e}"]) from e
    if len(rows) > MAX_ROWS:
        raise LedgerError([f"{len(rows)} tests; this desk reads at most {MAX_ROWS} at a time"])
    for n, raw in rows:
        r = {c: (raw.get(c) or "").strip() for c in COLUMNS}
        bad = [f"line {n}: {c} is empty" for c in COLUMNS[:7] if not r[c]]
        bad += [f"line {n}: {c} is longer than 80 characters" for c in COLUMNS[:7] if len(r[c]) > 80]
        try:
            ended = date.fromisoformat(r["ended"])
        except ValueError:
            ended = date.min
            bad += [f"line {n}: ended must be a date like 2026-03-31"] if r["ended"] else []
        if r["source"] and r["source"] not in ("log", "case_study"):
            bad.append(f"line {n}: source must be log or case_study")
        if r["shared"] and r["shared"].lower() not in ("yes", "no"):
            bad.append(f"line {n}: shared must be yes or no")
        k = {}
        for c in COUNTS:
            if r[c].isascii() and r[c].isdigit() and len(r[c]) <= 10:
                k[c] = int(r[c])
            else:
                bad.append(f"line {n}: {c} must be a whole number")
        for side in "ab":
            v, o = k.get(f"visitors_{side}"), k.get(f"orders_{side}")
            if v == 0:
                bad.append(f"line {n}: visitors_{side} is zero")
            elif v is not None and o is not None and o > v:
                bad.append(f"line {n}: orders_{side} is larger than visitors_{side}")
        if r["test_id"] in ids:
            bad.append(f"line {n}: test_id {r['test_id']} is already used on line {ids[r['test_id']]}")
        ids.setdefault(r["test_id"], n)
        was, line = verticals.setdefault(r["store"], (r["vertical"], n))
        if was != r["vertical"]:
            bad.append(f"line {n}: {r['store']} is {was} on line {line} and {r['vertical']} here")
        problems += bad
        if not bad:
            tests.append(Test(r["test_id"], ended, r["store"], r["vertical"], r["play"], r["source"],
                              r["shared"].lower() == "yes", **k))
    if problems:
        raise LedgerError(problems)
    if not tests:
        raise LedgerError(["The ledger has no tests under its first line"])
    # Permission belongs to the store: one "no" covers every test it ever ran.
    private = {t.store for t in tests if not t.shared}
    for t in tests:
        t.shared = t.store not in private
    return tests


def dump(tests: list[Test]) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(COLUMNS)
    for t in tests:
        w.writerow([t.test_id, t.ended.isoformat(), t.store, t.vertical, t.play, t.source,
                    "yes" if t.shared else "no", *(getattr(t, c) for c in COUNTS)])
    return out.getvalue()
