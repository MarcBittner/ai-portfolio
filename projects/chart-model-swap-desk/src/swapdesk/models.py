"""Two models answered the same yes/no questions about the same charts."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

YesNo = Literal["yes", "no"]
MAX_CASES = 300


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class Case(Strict):
    """One chart on which the two models disagree."""

    id: Short
    text: Annotated[str, Field(max_length=6000)] = ""
    current: YesNo
    candidate: YesNo
    answer: Literal["yes", "no", "unclear"] | None = None
    sample_answer: Literal["yes", "no", "unclear"] | None = None

    @model_validator(mode="after")
    def differs(self):
        if self.current == self.candidate:
            raise ValueError(f"chart {self.id}: both models say {self.current}, so it does not belong here")
        return self


class Question(Strict):
    id: Annotated[str, Field(pattern=r"^[a-z0-9-]{1,40}$")]
    name: Short
    ask: Annotated[str, Field(max_length=300)] = ""
    rule: Annotated[str, Field(max_length=800)] = ""
    harmful: YesNo
    words: Annotated[list[Short], Field(max_length=40)] = []
    charts: Annotated[int, Field(ge=1, le=1_000_000)]
    cases: Annotated[list[Case], Field(max_length=MAX_CASES)] = []

    @model_validator(mode="after")
    def counts(self):
        if len(self.cases) > self.charts:
            raise ValueError(f"{self.name}: more disagreements than charts")
        ids = [c.id for c in self.cases]
        if len(set(ids)) < len(ids):
            raise ValueError(f"{self.name}: a chart is listed twice")
        return self


class Settings(Strict):
    limit: Annotated[float, Field(ge=0.5, le=200)] = 10
    sureness: Literal[90, 95, 99] = 95
    limit_moved: bool = False
    volume: Annotated[int, Field(ge=0, le=100_000_000)] = 200_000
    current_price: Annotated[float, Field(ge=0, le=100_000)] = 21
    candidate_price: Annotated[float, Field(ge=0, le=100_000)] = 4
    current_seconds: Annotated[float, Field(ge=0, le=3600)] = 6.5
    candidate_seconds: Annotated[float, Field(ge=0, le=3600)] = 2.1
    minutes: Annotated[float, Field(ge=0, le=600)] = 6


class Desk(Strict):
    questions: Annotated[list[Question], Field(min_length=1, max_length=8)]
    settings: Settings = Settings()

    @model_validator(mode="after")
    def names(self):
        ids = [q.id for q in self.questions]
        if len(set(ids)) < len(ids):
            raise ValueError("a question is listed twice")
        return self
