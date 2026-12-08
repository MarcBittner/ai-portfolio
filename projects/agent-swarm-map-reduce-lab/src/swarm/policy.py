"""The expense policy as code. Its output is the ground truth every strategy is scored against."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

LIMIT = 500.0
MEAL_CAP = 75.0
RESTRICTED = ("Lucky Star Casino", "Gem & Jewel Co", "Velvet Room Club")
CLASSES = ("duplicate", "split_purchase", "restricted_merchant", "per_diem")
RULE_TEXT = (
    f"1) duplicate: same employee, merchant and amount within 2 days of an earlier charge. "
    f"2) split_purchase: same employee, merchant and day, each charge at most ${LIMIT:.0f} but together over ${LIMIT:.0f}. "
    f"3) restricted_merchant: merchant is one of {', '.join(RESTRICTED)}. "
    f"4) per_diem: a meal over ${MEAL_CAP:.0f} without the word approved in the memo."
)


@dataclass(frozen=True)
class Rec:
    id: str
    emp: str
    day: int
    merchant: str
    cat: str
    amount: float
    memo: str

    def line(self) -> str:
        return f"{self.id} {self.emp} day {self.day} {self.merchant} ({self.cat}) ${self.amount:.2f} {self.memo}".strip()


@dataclass(frozen=True)
class Violation:
    rec_id: str
    cls: str
    evidence: tuple[str, ...]


def find_violations(recs: list[Rec]) -> dict[str, Violation]:
    out: dict[str, Violation] = {}
    for r in recs:
        if r.merchant in RESTRICTED:
            out[r.id] = Violation(r.id, "restricted_merchant", (r.id,))
        elif r.cat == "meals" and r.amount > MEAL_CAP and "approved" not in r.memo:
            out[r.id] = Violation(r.id, "per_diem", (r.id,))
    by_key: dict[tuple, list[Rec]] = defaultdict(list)
    for r in recs:
        by_key[(r.emp, r.merchant)].append(r)
    for rows in by_key.values():
        rows.sort(key=lambda r: (r.day, r.id))
        for i, r in enumerate(rows):
            for prev in rows[:i]:
                if prev.amount == r.amount and 0 <= r.day - prev.day <= 2 and r.id not in out:
                    out[r.id] = Violation(r.id, "duplicate", (prev.id, r.id))
                    break
        by_day: dict[int, list[Rec]] = defaultdict(list)
        for r in rows:
            by_day[r.day].append(r)
        for group in by_day.values():
            if len(group) >= 2 and all(g.amount <= LIMIT for g in group) and sum(g.amount for g in group) > LIMIT:
                ids = tuple(g.id for g in group)
                for g in group:
                    out.setdefault(g.id, Violation(g.id, "split_purchase", ids))
    return out
