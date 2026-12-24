from datetime import date as Date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .criteria import CRITERIA

Stage = Literal["analysis", "design", "development", "evaluation"]
Days = Annotated[float, Field(ge=0, le=1000)]


def known_flags(flags: list[str] | None) -> list[str] | None:
    if flags is None:
        return None
    unknown = sorted(set(flags) - set(CRITERIA))
    if unknown:
        raise ValueError(f"unknown flag {', '.join(unknown)}; use {', '.join(CRITERIA)}")
    return sorted(set(flags))


class Row(BaseModel):
    """One work product. `None` flags mean nobody has read it yet; an empty list means read and found sound."""
    work_id: str = Field(min_length=1, max_length=40)
    date: Date
    group: str = Field(min_length=1, max_length=60)
    stage: Stage
    title: str = Field(default="", max_length=160)
    status: Literal["done", "due", "practice"] = "done"
    lead_flags: list[str] | None = None
    second_flags: list[str] | None = None
    baseline_days: Days | None = None
    signoff_days: Days | None = None
    rework_days: Days | None = None

    _flags = field_validator("lead_flags", "second_flags")(known_flags)

    @field_validator("work_id", "group", "title")
    @classmethod
    def plain(cls, v: str) -> str:
        v = v.strip()
        if v[:1] in ("=", "+", "-", "@"):
            raise ValueError("text may not start with = + - or @, a spreadsheet would run it as a formula")
        return v


class Settings(BaseModel):
    hours: float = Field(default=12, ge=0, le=60)
    coaching_hours: float = Field(default=2, ge=0, le=60)
    peer_hours: float = Field(default=1.5, ge=0, le=20)
    catch_bar: float = Field(default=0.8, ge=0.5, le=1)
    critical: list[str] = [k for k, c in CRITERIA.items() if c.critical]

    _flags = field_validator("critical")(known_flags)

    @model_validator(mode="after")
    def coaching_fits(self) -> "Settings":
        if self.coaching_hours > self.hours:
            raise ValueError("coaching hours cannot be more than your hours this week")
        return self


class Cell(BaseModel):
    group: str
    stage: Stage
    state: Literal["solo", "paired", "hold", "unproven", "empty"]
    reason: str
    next_step: str
    reads: int = 0
    flaws: int = 0
    caught: int = 0
    catch_rate: float | None = None
    confirm_rate: float | None = None
    missed: dict[str, int] = {}
    due: int = 0
    open_due: int = 0


class Speed(BaseModel):
    pieces: int
    at_signoff: int
    after_rework: int


class Read(BaseModel):
    work_id: str
    title: str
    group: str
    stage: Stage
    minutes: int
    reader: str = "you"
    why: str = ""
    lead_ready: bool = True


class Session(BaseModel):
    group: str
    stage: Stage
    focus: str
    minutes_back: int
    why: str


class Plan(BaseModel):
    used_minutes: int
    reading_budget: int
    reads: list[Read]
    peer_reads: list[Read]
    waiting: list[Read]
    waiting_minutes: int
    waiting_without_coaching: int
    coaching: list[Session]
    stop: list[str]


class Board(BaseModel):
    as_of: Date | None
    groups: list[str]
    cells: dict[str, dict[str, Cell]]
    speed: dict[str, Speed | None]
    plan: Plan
    headline: str
    trap: str
    sponsor: str


class Outcome(BaseModel):
    work_id: str
    lead_flags: list[str]
    second_flags: list[str]
    missed: list[str]
    critical_missed: list[str]
    false_alarms: list[str]
