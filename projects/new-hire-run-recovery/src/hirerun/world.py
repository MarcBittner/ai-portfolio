"""Everything a visitor's screen needs, as one value that travels between browser and server."""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Fault = Literal["lost_request", "lost_answer", "refuse", "down"]
ROLES = {"Support agent": ["Email", "Chat", "Ticket desk"], "Account manager": ["Email", "Chat", "CRM"],
         "Data analyst": ["Email", "Chat", "Data warehouse"], "Recruiter": ["Email", "Chat", "Applicant tracker"]}


class Facts(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    role: str = Field(max_length=60)
    manager: str = Field(min_length=1, max_length=80)
    start: date = Field(ge=date(2020, 1, 1), le=date(2099, 12, 31))
    salary: int = Field(gt=0, le=5_000_000)
    laptop: Literal["Windows", "Mac"] = "Windows"
    withdrawn: bool = False


class Hire(BaseModel):
    id: str = Field(pattern=r"^h\d{1,3}$")
    facts: Facts
    approved: int = Field(ge=0, le=5_000_000)
    finance_ok: int | None = None


class Record(BaseModel):
    id: str = Field(max_length=20)
    system: str = Field(max_length=20)
    ref: str = Field(max_length=10)
    payload: dict[str, str]
    created: date
    state: Literal["live", "cancelled"] = "live"


class Entry(BaseModel):
    day: date
    hire: str
    step: str
    call: str
    outcome: Literal["sent", "done", "no answer", "refused", "person"]
    note: str = Field(max_length=400)


class World(BaseModel):
    today: date = Field(ge=date(2020, 1, 1), le=date(2099, 12, 31))
    hires: list[Hire] = Field(default=[], max_length=20)
    records: list[Record] = Field(default=[], max_length=600)
    journal: list[Entry] = Field(default=[], max_length=2000)
    faults: dict[str, Fault] = {}
    known: dict[str, list[str]] = {}
    unknown: list[str] = []

    @model_validator(mode="after")
    def _whole(self) -> World:
        ids = {r.id for r in self.records}
        if len(ids) != len(self.records) or any(i not in ids for got in self.known.values() for i in got):
            raise ValueError("the records do not fit together")
        return self

    def hire(self, id: str) -> Hire:
        found = next((h for h in self.hires if h.id == id), None)
        if found is None:
            raise LookupError(f"There is no hire {id}.")
        return found

    def record(self, id: str) -> Record:
        return next(r for r in self.records if r.id == id)
