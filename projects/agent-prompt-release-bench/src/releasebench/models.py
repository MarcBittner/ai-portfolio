"""What a visitor may send: the agent definition, the test requests and the facts a person says are right."""
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Category = Literal["supplies", "services", "construction"]
Route = Literal["card", "contracting", "ask", "hold"]
Step = Literal["read", "lookup", "decide", "reply"]
STEPS: tuple[Step, ...] = ("read", "lookup", "decide", "reply")
Money = Annotated[float, Field(gt=0, le=1_000_000_000, allow_inf_nan=False)]
Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class CategoryWords(Strict):
    supplies: str = Field(max_length=600)
    services: str = Field(max_length=600)
    construction: str = Field(max_length=600)


class ReadStep(Strict):
    total_rule: Literal["first", "largest", "labelled"]
    total_unsure: Literal["ask", "guess"]
    newest_only: bool
    words: CategoryWords
    note: str = Field(default="", max_length=600)


class LookupStep(Strict):
    in_force_only: bool
    search_with: Literal["category", "request"]
    passages: int = Field(ge=1, le=5)


class DecideStep(Strict):
    split_days: int = Field(ge=0, le=365)


class ReplyStep(Strict):
    cite_rule: bool
    note: str = Field(default="", max_length=600)


class Definition(Strict):
    read: ReadStep
    lookup: LookupStep
    decide: DecideStep
    reply: ReplyStep


class Earlier(Strict):
    on: date
    vendor: Line
    amount: Money


class Request(Strict):
    unit: Line
    received: date
    email: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=6000)]
    earlier: list[Earlier] = Field(default_factory=list, max_length=20)


class Facts(Strict):
    total: Money | None = None
    category: Category | None = None
    vendor: Line | None = None


class Expected(Facts):
    route: Route


class Case(Strict):
    id: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9-]{1,12}$")]
    title: Line
    request: Request
    expected: Expected


class Bench(Strict):
    published: Definition
    draft: Definition
    cases: list[Case] = Field(min_length=1, max_length=40)
    runner: Literal["rules", "model"] = "rules"

    @model_validator(mode="after")
    def ids_are_unique(self):
        if len({c.id for c in self.cases}) != len(self.cases):
            raise ValueError("two tests share the same id")
        return self
