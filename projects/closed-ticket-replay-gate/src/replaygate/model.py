"""What a visitor can edit: the process map, the answers with their risk, and the limits."""
from typing import Literal

from pydantic import BaseModel, Field

PERSON = "Hand to a person"
Risk = Literal["information", "account", "restricted"]


class MapError(ValueError):
    """The map cannot be replayed. The text is shown to the reader."""


class Condition(BaseModel):
    """Either a ticket field with a value, or words of which the message must hold at least one."""
    field: str = Field("", max_length=60)
    value: str = Field("", max_length=200)
    words: list[str] = Field(default_factory=list, max_length=12)

    def say(self) -> str:
        if self.words:
            return "the message says " + " or ".join(f'"{w}"' for w in self.words)
        return f'{self.field.replace("_", " ")} is "{self.value}"'


class Step(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    when: list[Condition] = Field(default_factory=list, max_length=5)
    answer: str = Field(min_length=1, max_length=120)
    exception_of: str | None = Field(None, max_length=40)

    def say(self) -> str:
        return " and ".join(c.say() for c in self.when) or "every ticket"


class Map(BaseModel):
    goal: str = Field("", max_length=600)
    steps: list[Step] = Field(max_length=60)

    def step(self, sid: str) -> Step:
        return next(s for s in self.steps if s.id == sid)


class Answer(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    risk: Risk = "account"


class Settings(BaseModel):
    information_limit: float = Field(5, ge=1, le=20, allow_inf_nan=False)
    account_limit: float = Field(2, ge=1, le=20, allow_inf_nan=False)
    review_minutes: float = Field(2, ge=0, le=60, allow_inf_nan=False)
    rework_minutes: float = Field(20, ge=0, le=600, allow_inf_nan=False)

    def limit(self, risk: str) -> float:
        return (self.information_limit if risk == "information" else self.account_limit) / 100
