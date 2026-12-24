"""Shapes of everything that crosses an edge: map files, written answers, verdicts and served replies."""
import hashlib
import json
import re
from itertools import product
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Name = Annotated[str, Field(min_length=1, max_length=120)]
Verdict = Literal["wrong-result", "not-possible", "new-route", "new-wording", "depends-on", "not-checked", "works"]
VERDICTS: tuple[str, ...] = ("wrong-result", "not-possible", "new-route", "new-wording", "depends-on", "not-checked",
                             "works")
MAX_COMBINATIONS = 64


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Fact(Strict):
    label: Name
    question: Name
    values: list[Name] = Field(min_length=2, max_length=8)


class StateValue(Strict):
    label: Name
    values: list[Name] = Field(min_length=2, max_length=20)
    start: Name


class Control(Strict):
    label: Name
    kind: Literal["row", "button", "switch", "text"] = "row"
    leads_to: Name | None = None
    sets: dict[Name, Name] = {}
    toggles: Name | None = None
    notice: Annotated[str, Field(max_length=200)] | None = None
    when: dict[Name, Name] = {}


class Screen(Strict):
    title: Name
    controls: list[Control] = Field(max_length=200)


class AppMap(Strict):
    app: Name
    build: Name
    start: Name
    facts: dict[Name, Fact] = Field(default={}, max_length=8)
    state: dict[Name, StateValue] = Field(default={}, max_length=200)
    screens: dict[Name, Screen] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def references_exist(self) -> "AppMap":
        wrong = []
        if self.start not in self.screens:
            wrong.append(f"start: there is no screen '{self.start}'")
        for key, value in self.state.items():
            if value.start not in value.values:
                wrong.append(f"state.{key}: start value '{value.start}' is not one of its values")
        for key in self.facts:
            if key in self.state:
                wrong.append(f"facts.{key}: the same name is used for a state value")
        for sid, screen in self.screens.items():
            for c in screen.controls:
                at = f"screens.{sid}, control '{c.label}'"
                if c.leads_to and c.leads_to not in self.screens:
                    wrong.append(f"{at}: leads to '{c.leads_to}', which is not a screen")
                if c.toggles and len(getattr(self.state.get(c.toggles), "values", [])) != 2:
                    wrong.append(f"{at}: toggles '{c.toggles}', which is not a state value with two settings")
                for key, value in c.sets.items():
                    if key not in self.state or value not in self.state[key].values:
                        wrong.append(f"{at}: sets {key} = {value}, which the map does not declare")
                for key, value in c.when.items():
                    known = self.facts.get(key) or self.state.get(key)
                    if known is None or value not in known.values:
                        wrong.append(f"{at}: depends on {key} = {value}, which the map does not declare")
        if wrong:
            raise ValueError("; ".join(wrong[:10]))
        if len(self.combinations()) > MAX_COMBINATIONS:
            raise ValueError(f"the facts give more than {MAX_COMBINATIONS} kinds of customer")
        return self

    def used_facts(self) -> list[str]:
        used = {k for s in self.screens.values() for c in s.controls for k in c.when}
        return [k for k in self.facts if k in used]

    def combinations(self) -> list[dict[str, str]]:
        """Every kind of customer that the conditions of this map can tell apart."""
        names = self.used_facts()
        return [dict(zip(names, v, strict=True)) for v in product(*(self.facts[n].values for n in names))]

    def digest(self) -> str:
        return digest(json.dumps(self.model_dump(), sort_keys=True))


class Step(BaseModel):
    number: int
    text: str
    control: str | None = None


class Goal(BaseModel):
    kind: Literal["state", "screen"]
    name: str
    value: str | None = None

    def __str__(self) -> str:
        return f"screen {self.name}" if self.kind == "screen" else f"{self.name} = {self.value}"


class Answer(BaseModel):
    id: str
    title: str
    customers_say: list[str] = []
    verified_on: str = ""
    goal: Goal
    may_change: list[str] = []
    steps: list[Step]

    def controls(self) -> list[str]:
        return [s.control for s in self.steps if s.control]


class Shown(BaseModel):
    """One control as the phone shows it at one moment."""
    label: str
    kind: str
    value: str | None = None


class Frame(BaseModel):
    screen: str
    title: str
    controls: list[Shown]
    tapped: int | None = None
    step: int | None = None
    notice: str | None = None


class Run(BaseModel):
    """One answer carried out for one kind of customer."""
    facts: dict[str, str]
    outcome: Literal["reached", "elsewhere", "stopped", "vacuous"]
    wanted: str
    got: str
    reason: str
    changed_outside: list[str] = []
    stopped_at: int | None = None
    verdict: Verdict = "works"
    frames: list[Frame] = []


class Route(BaseModel):
    """What a search came back with. `found` is None when it met its limit of states first."""
    found: bool | None
    controls: list[str] = []
    states_visited: int


class Judgement(BaseModel):
    answer: str
    title: str
    verdict: Verdict
    depends_on: list[str] = []
    explanation: str
    runs: list[Run]
    states_visited: int = 0


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def same_words(label: str) -> str:
    """The form in which two control names are compared: case, spacing and end punctuation do not count."""
    return re.sub(r"\s+", " ", label).strip().strip(".:!…").strip().casefold()


def describe(facts: dict[str, str]) -> str:
    return ", ".join(f"{k} {v}" for k, v in facts.items()) or "every customer"
