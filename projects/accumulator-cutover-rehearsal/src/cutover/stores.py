"""The two services that keep what a member has already paid this year, and a reference that is right by definition.

Amounts are cents. `left` answers what a clinic asks: how much deductible and out-of-pocket is left for this member."""
import copy
import sqlite3
from typing import NamedTuple

YEAR = 2026
PERSON = (150_000, 600_000)  # deductible, out of pocket
FAMILY = (300_000, 1_200_000)


class Event(NamedTuple):
    t: int  # minutes since day 1, 00:00
    kind: str  # claim, pharmacy or lookup
    claim: str
    version: int  # 2 and up replace the version before; amounts of 0 take the claim back
    member: str
    year: int  # of the service, not of the payment
    ded: int
    oop: int
    was_ded: int  # what the version before had said
    was_oop: int


def family(member: str) -> str:
    return member.rsplit("-", 1)[0]


def left(member: str, sums: dict[str, tuple[int, int]]) -> tuple[int, int]:
    """The person's own limit or the family's, whichever is nearer."""
    out = []
    for i in (0, 1):
        used = {m: min(max(s[i], 0), PERSON[i]) for m, s in sums.items()}
        out.append(max(0, min(PERSON[i] - used.get(member, 0), FAMILY[i] - sum(used.values()))))
    return out[0], out[1]


class Old:
    """One row for a family, one fixed-width text in it, changed in place. Nothing remembers which claims are inside."""

    def __init__(self):
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("CREATE TABLE accum (family TEXT PRIMARY KEY, bal TEXT NOT NULL)")
        # for the report only: why this family's row is off. The real service does not know.
        self.faults: dict[str, set[str]] = {}
        self.known: dict[str, dict] = {}  # sums already read, forgotten when the family's row is written
        self.seen: set[tuple[str, int]] = set()

    def fork(self) -> "Old":
        other = Old()
        self.db.backup(other.db)
        other.faults, other.seen = copy.deepcopy(self.faults), set(self.seen)
        return other

    def row(self, fam: str) -> str:
        found = self.db.execute("SELECT bal FROM accum WHERE family = ?", (fam,)).fetchone()
        return found[0] if found else ""

    def sums(self, fam: str) -> dict[str, tuple[int, int]]:
        if fam not in self.known:
            parts = (p.split(":") for p in self.row(fam).split("|") if p)
            self.known[fam] = {f"{fam}-{who}": (int(d), int(o)) for who, d, o in parts}
        return self.known[fam]

    def apply(self, e: Event) -> None:
        fam = family(e.member)
        sums = dict(self.sums(fam))
        now = sums.get(e.member, (0, 0))
        wanted = now[0] + e.ded - e.was_ded, now[1] + e.oop - e.was_oop
        kept = tuple(min(max(w, 0), p) for w, p in zip(wanted, PERSON, strict=True))
        sums[e.member] = kept
        text = "|".join(f"{m.rsplit('-', 1)[1]}:{d:08d}:{o:08d}" for m, (d, o) in sorted(sums.items()))
        with self.db:
            self.db.execute("INSERT INTO accum VALUES (?, ?) ON CONFLICT (family) DO UPDATE SET bal = excluded.bal", (fam, text))
        self.known.pop(fam, None)
        if kept != wanted:
            self.blame(fam, "limit")
        if (e.claim, e.version) in self.seen:
            self.blame(fam, "resent")
        if e.year != YEAR:
            self.blame(fam, "year")
        self.seen.add((e.claim, e.version))

    def missed(self, e: Event) -> None:
        self.blame(family(e.member), "stopped")

    def blame(self, fam: str, why: str) -> None:
        self.faults.setdefault(fam, set()).add(why)

    def left(self, member: str) -> tuple[int, int]:
        return left(member, self.sums(family(member)))


class New:
    """A ledger: one row for each claim it recognises. The balance is a sum, and the limit is applied on reading."""

    KEYS = {"none": "", "number": ", UNIQUE (claim)", "version": ", UNIQUE (claim, version)"}

    def __init__(self, key: str = "version"):
        self.key = key
        self.known: dict[str, dict] = {}  # as in the old service
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("CREATE TABLE entry (claim TEXT NOT NULL, version INTEGER NOT NULL, family TEXT NOT NULL, member TEXT NOT NULL, "
                        f"year INTEGER NOT NULL, ded INTEGER NOT NULL, oop INTEGER NOT NULL{self.KEYS[key]})")
        self.db.execute("CREATE INDEX by_family ON entry (family, year)")

    def _values(self, e: Event) -> tuple:
        # without a key a correction can only be written as the difference to the version before
        ded, oop = (e.ded - e.was_ded, e.oop - e.was_oop) if self.key == "none" else (e.ded, e.oop)
        return e.claim, e.version, family(e.member), e.member, e.year, ded, oop

    def apply(self, e: Event) -> None:
        self.known.pop(family(e.member), None)
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO entry VALUES (?,?,?,?,?,?,?)", self._values(e))

    def batch(self, events: list[Event], fail_after: int | None = None) -> None:
        """One transaction. `fail_after` breaks it in the middle, as a killed job would."""
        self.known.clear()
        with self.db:
            self.db.executemany("INSERT OR IGNORE INTO entry VALUES (?,?,?,?,?,?,?)", [self._values(e) for e in events[:fail_after]])
            if fail_after is not None:
                raise RuntimeError("the copy job was killed")

    def open_with(self, fam: str, sums: dict[str, tuple[int, int]]) -> None:
        self.known.pop(fam, None)
        with self.db:
            self.db.executemany("INSERT OR IGNORE INTO entry VALUES (?,?,?,?,?,?,?)",
                                [(f"OPENING {m}", 1, fam, m, YEAR, d, o) for m, (d, o) in sums.items()])

    def rows(self, fam: str) -> list[tuple]:
        """claim, version, member, deductible, out of pocket"""
        return self.db.execute("SELECT claim, version, member, ded, oop FROM entry WHERE family = ? AND year = ? ORDER BY claim, version",
                               (fam, YEAR)).fetchall()

    def sums(self, fam: str) -> dict[str, tuple[int, int]]:
        if fam not in self.known:
            self.known[fam] = self._add(self.rows(fam))
        return self.known[fam]

    def _add(self, rows: list[tuple]) -> dict[str, tuple[int, int]]:
        if self.key == "version":
            rows = {r[0]: r for r in rows}.values()  # the highest version of a claim comes last
        out: dict[str, tuple[int, int]] = {}
        for _, _, m, d, o in rows:
            a, b = out.get(m, (0, 0))
            out[m] = a + d, b + o
        return out

    def left(self, member: str) -> tuple[int, int]:
        return left(member, self.sums(family(member)))


class Truth:
    """Every claim once, in its newest version, in the year of the service. Kept apart from both services."""

    def __init__(self):
        self.claims: dict[str, dict[str, Event]] = {}
        self.known: dict[str, dict] = {}

    def fork(self) -> "Truth":
        other = Truth()
        other.claims = {f: dict(c) for f, c in self.claims.items()}
        return other

    def apply(self, e: Event) -> None:
        if e.year != YEAR:
            return
        self.known.pop(family(e.member), None)
        mine = self.claims.setdefault(family(e.member), {})
        if e.claim not in mine or mine[e.claim].version < e.version:
            mine[e.claim] = e

    def sums(self, fam: str) -> dict[str, tuple[int, int]]:
        if fam in self.known:
            return self.known[fam]
        out: dict[str, tuple[int, int]] = {}
        for e in self.claims.get(fam, {}).values():
            d, o = out.get(e.member, (0, 0))
            out[e.member] = d + e.ded, o + e.oop
        self.known[fam] = out
        return out

    def left(self, member: str) -> tuple[int, int]:
        return left(member, self.sums(family(member)))
