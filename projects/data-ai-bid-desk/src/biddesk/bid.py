"""The bid file: what we know, what we do not, and the work each answer causes."""
from math import prod

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

CLIENT = "client"
MAX_CASES = 500


class BidError(ValueError):
    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


Label = str


class Role(Strict):
    label: Label = Field(max_length=80)
    label_fr: Label = Field("", max_length=80)
    people: int = Field(1, ge=1, le=9)
    day_cost: float = Field(ge=0, le=20_000)
    whole_project: bool = False


class Answer(Strict):
    label: str = Field(max_length=60, coerce_numbers_to_str=True)
    label_fr: str = Field("", max_length=60, coerce_numbers_to_str=True)
    chance: float = Field(ge=0, le=1000)


class Fact(Strict):
    label: Label = Field(max_length=80)
    label_fr: Label = Field("", max_length=80)
    question: str = Field(max_length=200)
    question_fr: str = Field("", max_length=200)
    ask_days: float = Field(1, ge=0, le=60)
    answers: list[Answer] = Field(min_length=2, max_length=5)


class Design(Strict):
    label: Label = Field(max_length=80)
    label_fr: Label = Field("", max_length=80)
    about: str = Field("", max_length=240)
    about_fr: str = Field("", max_length=240)
    not_if: dict[str, list[int]] = {}


class Task(Strict):
    label: Label = Field(max_length=80)
    label_fr: Label = Field("", max_length=80)
    role: str
    days: float = Field(ge=0, le=1000)
    after: list[str] = []
    by: dict[str, list[float]] = {}
    days_in: dict[str, float] = {}
    optional: bool = False
    loses: str = Field("", max_length=160)
    loses_fr: str = Field("", max_length=160)


class Bid(Strict):
    title: str = Field(max_length=100)
    title_fr: str = Field("", max_length=100)
    about: str = Field("", max_length=400)
    about_fr: str = Field("", max_length=400)
    price: float = Field(ge=1, le=1e9)
    deadline_weeks: float = Field(ge=1, le=300)
    least_margin: float = Field(25, ge=0, le=90)
    reserve: float = Field(10, ge=0, le=100)
    roles: dict[str, Role] = Field(min_length=1, max_length=8)
    facts: dict[str, Fact] = Field(min_length=1, max_length=8)
    designs: dict[str, Design] = Field(min_length=1, max_length=4)
    tasks: dict[str, Task] = Field(min_length=1, max_length=25)


class _Loader(yaml.SafeLoader):
    """Aliases can blow a small file up to gigabytes, and a bid has no use for them."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise BidError(["This file uses YAML aliases (*name). Write the value out instead."])
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        seen = set()
        for k, _ in node.value:
            if str(k.value) in seen:
                raise BidError([f"line {k.start_mark.line + 1}: {k.value} is written twice"])
            seen.add(str(k.value))
        return super().construct_mapping(node, deep)


_Loader.add_constructor("tag:yaml.org,2002:map", lambda loader, node: loader.construct_mapping(node, deep=True))


def parse(text: str) -> Bid:
    try:
        raw = yaml.load(text, _Loader)  # noqa: S506 - _Loader is a SafeLoader
    except RecursionError as e:
        raise BidError(["The file is nested too deeply"]) from e
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        where = f"line {mark.line + 1}: " if mark else ""
        raise BidError([f"{where}{getattr(e, 'problem', None) or 'this is not readable YAML'}"]) from e
    except ValueError as e:
        if isinstance(e, BidError):
            raise
        raise BidError([f"A value cannot be read: {e}"]) from e
    if not isinstance(raw, dict):
        raise BidError(["The file must start with title, price, roles, facts, designs and tasks"])
    try:
        bid = Bid.model_validate(raw)
    except ValidationError as e:
        raise BidError([f"{'.'.join(map(str, x['loc']))}: {x['msg'][0].lower()}{x['msg'][1:]}"
                        for x in e.errors()]) from e
    problems = _links(bid)
    if problems:
        raise BidError(problems)
    return bid


def _links(bid: Bid) -> list[str]:
    out = []
    if CLIENT in bid.roles:
        out.append("roles: client is kept for work the client does. Leave it out of the roles")
    for name, f in bid.facts.items():
        if sum(a.chance for a in f.answers) <= 0:
            out.append(f"{name}: at least one answer needs a chance above 0")
    for name, d in bid.designs.items():
        for f, bad in d.not_if.items():
            if f not in bid.facts:
                out.append(f"{name}: no fact called {f}")
            elif any(not 0 <= i < len(bid.facts[f].answers) for i in bad):
                out.append(f"{name}: {f} has answers 0 to {len(bid.facts[f].answers) - 1}")
    for name, t in bid.tasks.items():
        if t.role != CLIENT and t.role not in bid.roles:
            out.append(f"{name}: no role called {t.role}")
        out += [f"{name}: waits on {a}, which is not a task" for a in t.after if a not in bid.tasks]
        out += [f"{name}: no design called {d}" for d in t.days_in if d not in bid.designs]
        out += [f"{name}: days_in {d} must be 0 to 1000" for d, n in t.days_in.items() if not 0 <= n <= 1000]
        for f, factors in t.by.items():
            if f not in bid.facts:
                out.append(f"{name}: no fact called {f}")
            elif len(factors) != len(bid.facts[f].answers):
                out.append(f"{name}: {f} has {len(bid.facts[f].answers)} answers but {len(factors)} factors")
            elif any(not 0 <= x <= 20 for x in factors):
                out.append(f"{name}: factors must be 0 to 20")
    if not out:
        left = dict(bid.tasks)
        while ready := [n for n, t in left.items() if not any(a in left for a in t.after)]:
            for n in ready:
                del left[n]
        if left:
            out.append(f"These tasks wait on each other: {', '.join(left)}")
    cases = prod(len(f.answers) for f in bid.facts.values())
    if cases > MAX_CASES:
        out.append(f"The answers combine into {cases} cases. This desk works through at most {MAX_CASES}")
    return out
