"""Synthetic accounts. The demo clock is fixed so every walk-through shows the same decisions."""

from dataclasses import dataclass
from datetime import UTC, datetime

NOW = datetime(2026, 12, 8, 15, 30, tzinfo=UTC)


@dataclass(frozen=True)
class Account:
    id: str
    name: str
    balance: float
    days_past_due: int
    tz_offset: int
    income: float
    expenses: float
    liquid: float
    calls_7d: int = 0
    disputed: bool = False
    cease: bool = False
    hardship: bool = False
    preferred_channel: str | None = None
    story: str = ""

    @property
    def capacity(self) -> float:
        return max(self.income - self.expenses, 0.0)

    @property
    def segment(self) -> str:
        return "early" if self.days_past_due < 60 else "mid" if self.days_past_due < 150 else "late"


ACCOUNTS: dict[str, Account] = {
    a.id: a
    for a in (
        Account("A-1001", "Dana", 1840.0, 95, -5, 3200, 2500, 400, calls_7d=2, preferred_channel="sms",
                story="Steady job, small monthly surplus, little cash on hand. Prefers text messages."),
        Account("A-1002", "Marcus", 6200.0, 210, -8, 4100, 3900, 150, calls_7d=1, hardship=True,
                story="Lost hours at work, medical bills. Pacific time: it is before 8 am for him right now."),
        Account("A-1003", "Priya", 920.0, 40, -6, 5200, 2900, 2600, calls_7d=0,
                story="Recently late, healthy savings. A lump sum is realistic."),
        Account("A-1004", "Leon", 3300.0, 150, -5, 3800, 3000, 700, calls_7d=3, disputed=True,
                story="Wrote in to dispute the debt. Collection must pause until the debt is verified."),
        Account("A-1005", "Tamsin", 2150.0, 120, -7, 3500, 2900, 500, calls_7d=1, cease=True,
                story="Asked in writing that all contact stop."),
        Account("A-1006", "Omar", 4750.0, 130, -6, 4600, 3300, 900, calls_7d=7,
                story="Already called seven times this week: phone calls are capped, other channels are not."),
    )
}
