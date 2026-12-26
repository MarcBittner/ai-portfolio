"""The case, the settings of an agent version, and what can go wrong during a run."""
import json
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Money = Annotated[float, Field(ge=0, le=10_000_000, allow_inf_nan=False)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Visit(Strict):
    date: date
    amount: Money


class Provider(Strict):
    name: Name
    channel: Literal["portal", "fax"] = "fax"
    days: int = Field(10, ge=0, le=120)
    visits: list[Visit] = Field(default_factory=list, max_length=40)


class Case(Strict):
    """`corrected_*` and `extra_provider` are what the client or a provider may tell the firm later."""
    client: Name
    accident: date
    providers: list[Provider] = Field(min_length=1, max_length=5)
    corrected_accident: date
    corrected_bill: Money
    extra_provider: Provider

    @model_validator(mode="after")
    def names_differ(self):
        names = [p.name.lower() for p in self.providers]
        if len({*names, self.extra_provider.name.lower()}) <= len(names):
            raise ValueError("a provider is listed twice, or the extra provider is already on the case")
        return self


class AccidentDate(Strict):
    type: Literal["accident_date"] = "accident_date"
    date: date


class NewProvider(Strict):
    type: Literal["new_provider"] = "new_provider"
    provider: Provider


class Bill(Strict):
    """The last visit of this provider gets a corrected amount."""
    type: Literal["bill"] = "bill"
    provider: Name
    amount: Money


class Withdrawn(Strict):
    type: Literal["withdrawn"] = "withdrawn"


Change = Annotated[AccidentDate | NewProvider | Bill | Withdrawn, Field(discriminator="type")]


class Version(Strict):
    unclear: Literal["again", "skip", "look"]
    restart: Literal["over", "log"]
    facts: Literal["once", "each"]
    approval: Literal["case", "letter"]


class Fault(Strict):
    kind: Literal["lost_before", "answer_lost", "stopped_before", "stopped_after"]
    moment: Annotated[str, StringConstraints(max_length=20)]


class Scenario(Strict):
    """One thing that goes wrong at one step. `also` adds a system fault to a change of the case."""
    kind: Literal["lost_before", "answer_lost", "stopped_before", "stopped_after", "accident_date", "new_provider", "bill",
                  "withdrawn"] | None = None
    moment: Annotated[str, StringConstraints(max_length=20)] | None = None
    changes: list[Change] = Field(default_factory=list, max_length=8)
    title: Annotated[str, StringConstraints(max_length=300)] = ""
    also: Fault | None = None


_raw = json.loads((Path(__file__).parent / "sample.json").read_text("utf8"))
SAMPLE, SAMPLE_NOTE = Case.model_validate(_raw["case"]), _raw["note"]
