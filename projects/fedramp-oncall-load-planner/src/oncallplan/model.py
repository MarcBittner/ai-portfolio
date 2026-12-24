from dataclasses import dataclass, field
from datetime import date, datetime

SEVERITIES = ("sev1", "sev2", "sev3")
KINDS = ("availability", "capacity", "security")
BOUNDARIES = ("commercial", "fedramp")
OUTCOMES = ("self_cleared", "no_action", "action", "incident")
REAL = ("action", "incident")

# Longest a real page may be held back, in minutes. A sev3 may wait for the next business morning.
BUDGET_MIN = {"sev1": 5, "sev2": 15, "sev3": 16 * 60}


@dataclass(frozen=True)
class Page:
    id: str
    fired_at: datetime
    alert: str
    boundary: str
    severity: str
    kind: str
    open_min: int
    outcome: str
    paged: str
    incident: str = ""

    @property
    def real(self) -> bool:
        return self.outcome in REAL


@dataclass(frozen=True)
class Person:
    name: str
    utc_offset: float
    cleared: bool
    cleared_from: date | None = None
    leave: tuple[tuple[date, date], ...] = ()


@dataclass(frozen=True)
class Change:
    """One proposed change to one alert rule."""

    hold: int = 0  # page only if still firing after this many minutes
    group: int = 0  # repeats within this many minutes of a page join it
    ticket: bool = False  # never page; queue for the next business morning
    mute: bool = False

    @property
    def empty(self) -> bool:
        return self == Change()


@dataclass
class Result:
    pages_before: int = 0
    pages_after: int = 0
    night_before: int = 0
    night_after: int = 0
    tickets: int = 0
    lost: list[str] = field(default_factory=list)
    late: list[str] = field(default_factory=list)
    hidden: list[str] = field(default_factory=list)
    delays: dict[str, int] = field(default_factory=dict)
    fate: dict[str, str] = field(default_factory=dict)
    delivered: list[tuple[Page, datetime]] = field(default_factory=list)

    @property
    def safe(self) -> bool:
        return not (self.lost or self.late or self.hidden)
