"""Seed for the fictional Ridgeline Outfitters discount table: 12 rows, 4 versions, 8 cases."""

from __future__ import annotations

from collections import OrderedDict
from typing import Any

from pydantic import BaseModel

from rulebricks_demo.engine import PROMOS, REGIONS, Row, evaluate

COMPANY = "Ridgeline Outfitters"
ALL_R, ALL_P = list(REGIONS), list(PROMOS)
DOMESTIC = ["west", "east", "central"]
NO_SPRING = ["none", "VIP"]

_V3: list[tuple[Any, ...]] = [
    ("Platinum, $1,000 and over, international (export review)", ["platinum"], ["intl"], ALL_P, 1000, None, 15, True),
    ("Platinum, $1,000 and over, domestic", ["platinum"], DOMESTIC, ALL_P, 1000, None, 15, False),
    ("Platinum with VIP code, under $1,000", ["platinum"], ALL_R, ["VIP"], 0, 1000, 20, True),
    ("Platinum, under $1,000", ["platinum"], ALL_R, ["none", "SPRING10"], 0, 1000, 11, False),
    ("Gold, $1,000 and over", ["gold"], ALL_R, ALL_P, 1000, None, 11, False),
    ("Gold, $500 to $1,000", ["gold"], ALL_R, ALL_P, 500, 1000, 10, False),
    ("Gold, under $500", ["gold"], ALL_R, ALL_P, 0, 500, 6, False),
    ("Silver with SPRING10 code", ["silver"], ALL_R, ["SPRING10"], 0, None, 8, False),
    ("Silver, no spring code", ["silver"], ALL_R, NO_SPRING, 0, None, 3, False),
    ("Bronze with SPRING10 code", ["bronze"], ALL_R, ["SPRING10"], 0, None, 4, False),
    ("Bronze, $1,500 and over, no spring code", ["bronze"], ALL_R, NO_SPRING, 1500, None, 3, True),
    ("Bronze, under $1,500, no spring code", ["bronze"], ALL_R, NO_SPRING, 0, 1500, 0, False),
]


def _rows(table: list[tuple[Any, ...]]) -> list[Row]:
    return [
        Row(
            id=f"r{i:02d}",
            name=t[0],
            tier=t[1],
            region=t[2],
            promo=t[3],
            total_min=t[4],
            total_max=t[5],
            discount=t[6],
            approval=t[7],
        )
        for i, t in enumerate(table, 1)
    ]


def _tweak(table: list[tuple[Any, ...]], changes: dict[int, int]) -> list[tuple[Any, ...]]:
    return [
        (*t[:6], changes.get(i, t[6]), t[7]) for i, t in enumerate(table, 1)
    ]


class Version(BaseModel):
    n: int
    status: str
    note: str
    author: str
    date: str
    rows: list[Row]


class Case(BaseModel):
    id: str
    name: str
    input: dict[str, Any]
    expect_discount: int
    expect_approval: bool


CASES = [
    ("Platinum VIP code, $300, west", "platinum", "west", "VIP", 300, 20, True),
    ("Platinum, $1,200, international", "platinum", "intl", "none", 1200, 15, True),
    ("Gold, $750, east", "gold", "east", "none", 750, 10, False),
    ("Gold, $1,500, west", "gold", "west", "none", 1500, 11, False),
    ("Silver with SPRING10, $200", "silver", "west", "SPRING10", 200, 8, False),
    ("Silver, no code, $900, central", "silver", "central", "none", 900, 3, False),
    ("Bronze, $1,800, international", "bronze", "intl", "none", 1800, 3, True),
    ("Bronze, $60, west", "bronze", "west", "none", 60, 0, False),
]


class Session:
    def __init__(self) -> None:
        v1 = _tweak(_V3, {3: 18, 5: 8, 6: 7, 9: 2})
        v2 = _tweak(_V3, {3: 18, 5: 10, 9: 2})
        v4 = _tweak(_V3, {4: 12, 10: 5})
        meta = [
            (1, "published", "Initial launch table", "ridgeline-ops", "2026-03-02", v1),
            (2, "published", "Raise gold tiers, add VIP review", "ridgeline-ops", "2026-06-18", v2),
            (3, "published", "Export review for large international orders", "m.alvarez", "2026-09-09", _V3),
            (4, "draft", "Spring promo tweaks", "m.alvarez", "2026-12-01", v4),
        ]
        self.versions = [
            Version(n=n, status=s, note=note, author=a, date=d, rows=_rows(t))
            for n, s, note, a, d, t in meta
        ]
        self.cases = [
            Case(
                id=f"c{i}",
                name=name,
                input={"tier": tier, "region": region, "promo": promo, "total": total},
                expect_discount=disc,
                expect_approval=appr,
            )
            for i, (name, tier, region, promo, total, disc, appr) in enumerate(CASES, 1)
        ]
        self.next_row = 13

    def version(self, n: int) -> Version | None:
        return next((v for v in self.versions if v.n == n), None)

    @property
    def draft(self) -> Version:
        return self.versions[-1]

    @property
    def live(self) -> Version:
        return next(v for v in reversed(self.versions) if v.status == "published")

    def new_row_id(self) -> str:
        rid = f"r{self.next_row:02d}"
        self.next_row += 1
        return rid

    def run_cases(self, rows: list[Row]) -> list[dict[str, Any]]:
        out = []
        for c in self.cases:
            outcome, _ = evaluate(rows, c.input)
            ok = (
                outcome.discount_pct == c.expect_discount
                and outcome.approval_required == c.expect_approval
            )
            row = next((r for r in rows if r.id == outcome.matched_row), None)
            out.append(
                {
                    "id": c.id,
                    "name": c.name,
                    "input": c.input,
                    "expected": {"discount_pct": c.expect_discount, "approval_required": c.expect_approval},
                    "got": outcome.model_dump(),
                    "ok": ok,
                    "row_n": outcome.matched_n,
                    "row_name": row.name if row else None,
                }
            )
        return out


class Store:
    def __init__(self, cap: int = 400) -> None:
        self.cap = cap
        self._s: OrderedDict[str, Session] = OrderedDict()

    def get(self, sid: str) -> Session:
        sid = sid[:64] or "shared"
        if sid in self._s:
            self._s.move_to_end(sid)
            return self._s[sid]
        sess = self._s[sid] = Session()
        while len(self._s) > self.cap:
            self._s.popitem(last=False)
        return sess

    def reset(self, sid: str) -> Session:
        self._s.pop(sid[:64] or "shared", None)
        return self.get(sid)

