from datetime import date

from pydantic import BaseModel, Field


class Rule(BaseModel):
    """What the account executives accept. Every value can be changed on the page."""
    industries: list[str] = Field(default=["Wholesale", "Manufacturing", "Distribution"], min_length=1, max_length=20)
    regions: list[str] = Field(default=["United States", "United Kingdom", "Canada"], min_length=1, max_length=20)
    min_employees: int = Field(50, ge=1, le=1_000_000)
    max_employees: int = Field(1000, ge=1, le=1_000_000)
    need_pain: bool = True
    need_decider: bool = True
    need_timing: bool = True
    need_time: bool = True
    max_start_months: int = Field(6, ge=1, le=36)
    contract_lead_months: int = Field(3, ge=0, le=24)
    target: int = Field(5, ge=1, le=100)


class ModelFinding(BaseModel):
    """One claim by the language model about the call. It counts only after reading.py's rules confirm it."""
    kind: str = Field(max_length=30)
    turn: int
    quote: str = Field(max_length=2000)


class Call(BaseModel):
    id: str = Field(max_length=60)
    company: str = Field(min_length=1, max_length=80)
    contact: str = Field(min_length=1, max_length=80)
    title: str = Field("", max_length=80)
    industry: str = Field(max_length=60)
    region: str = Field(max_length=60)
    employees: int | None = Field(None, ge=1, le=10_000_000)
    invited: list[str] = Field(default=[], max_length=10)
    call_date: date = Field(ge=date(2000, 1, 1), le=date(2100, 1, 1))
    meeting: str = Field("", max_length=60)
    transcript: str = Field(min_length=1, max_length=20_000)
    rep_name: str = Field("", max_length=40)
    ai: list[ModelFinding] = Field(default=[], max_length=60)
    tries: dict[str, tuple[str, str]] = {}


class Fact(BaseModel):
    key: str
    label: str
    status: str  # stated, only_agreed, missing, against, not_needed, not_heard
    text: str
    quote: str = ""
    turn: int | None = None
    asked: str | None = None
    by: str = "rules"


class Ask(BaseModel):
    key: str
    question: str
    why: str


class TurnOut(BaseModel):
    n: int
    who: str
    name: str
    text: str


class Review(BaseModel):
    id: str
    verdict: str  # ready, callback, later, release, stop
    reason: str
    next_step: str
    call_again: date | None = None
    facts: list[Fact]
    ask: list[Ask]
    crm_fixes: list[str]
    crm: dict[str, str]
    note: str
    turns: list[TurnOut]
    dropped: list[str] = []


class Week(BaseModel):
    reviews: list[Review]
    booked: int
    ready: int
    savable: int
    target: int
