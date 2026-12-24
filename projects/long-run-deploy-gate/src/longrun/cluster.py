"""The cluster file: nodes, running simulations, and when the shop floor needs each result."""

from datetime import datetime
from typing import Annotated

import yaml
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError

from .jobspec import MAX_CHARS, InputError, seconds, signal_name


def _duration(value) -> float:
    if isinstance(value, bool) or value is None:
        raise ValueError("write a duration such as 30s, 10m or 1h30m")
    return seconds(value, "the value")


def _optional_duration(value) -> float | None:
    if value is None or str(value).lower() == "none":
        return None
    length = _duration(value)
    if length < 60:
        raise ValueError("a checkpoint interval must be at least 1m, or none")
    return length


def _signal(value) -> str | None:
    return None if value is None or str(value).lower() == "none" else signal_name(value)


def _local(value) -> datetime:
    try:
        when = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).strip())
    except ValueError:
        raise ValueError("write a time such as 2026-03-12 16:10") from None
    if when.tzinfo:
        raise ValueError("write shop time, without a time zone")
    if not 2000 <= when.year <= 2200:
        raise ValueError("write a year between 2000 and 2200")
    return when


Duration = Annotated[float, BeforeValidator(_duration), Field(ge=0, le=90 * 86400)]
Interval = Annotated[float | None, BeforeValidator(_optional_duration)]
Signal = Annotated[str | None, BeforeValidator(_signal)]
When = Annotated[datetime, BeforeValidator(_local)]
Size = Annotated[int, Field(ge=0, le=10_000_000)]
Name = Annotated[str, Field(min_length=1, max_length=80)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", coerce_numbers_to_str=True)


class Policy(Strict):
    max_lost_work: Duration = 3600


class Timing(Strict):
    start_up: Duration = 300
    prepare: Duration = 1200


class Node(Strict):
    name: Name
    datacenter: Name
    cleared: bool = False
    cpu: Size
    memory: Size
    gpus: Size = 0
    max_kill_timeout: Duration = 30
    meta: dict[str, str] = {}


class Other(Strict):
    name: Name
    node: Name
    cpu: Size = 0
    memory: Size = 0
    gpus: Size = 0


class Run(Strict):
    index: Annotated[int, Field(ge=0, le=100_000)]
    group: Name | None = None
    part: Name
    controlled: bool = False
    node: Name
    started: When
    ends: When
    checkpoint_every: Interval = None
    save_takes: Duration = 0
    saves_on: Signal = None
    kill_timeout: Duration | None = None  # only if the process was started with another value than the jobspec shows
    needed_by: When | None = None
    machine: Name | None = None


class Cluster(Strict):
    now: When
    policy: Policy = Policy()
    timing: Timing = Timing()
    nodes: Annotated[list[Node], Field(min_length=1, max_length=200)]
    others: Annotated[list[Other], Field(max_length=500)] = []
    runs: Annotated[list[Run], Field(max_length=60)] = []


class _Loader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        # A few nested aliases can unfold to gigabytes.
        if self.check_event(yaml.AliasEvent):
            raise InputError("The cluster file uses a YAML alias (*name). Write the value out.")
        return super().compose_node(parent, index)


def load(text: str) -> Cluster:
    if len(text) > MAX_CHARS:
        raise InputError(f"The cluster file is longer than {MAX_CHARS:,} characters.")
    try:
        raw = yaml.load(text, Loader=_Loader)
    except (yaml.YAMLError, RecursionError, ValueError) as error:
        if isinstance(error, InputError):
            raise
        mark = getattr(error, "problem_mark", None)
        raise InputError(f"The cluster file is not valid YAML{f' near line {mark.line + 1}' if mark else ''}.") from None
    if not isinstance(raw, dict):
        raise InputError("The cluster file must have the keys now, nodes and runs.")
    try:
        cluster = Cluster.model_validate(raw)
    except ValidationError as error:
        first = error.errors()[0]
        place = ".".join(str(part) for part in first["loc"])
        said = first["msg"].removeprefix("Value error, ")
        if first["type"] == "string_type":
            said = 'write this value in quotes, for example "yes"'
        raise InputError(f"Cluster file, {place}: {said}.") from None
    names = [node.name for node in cluster.nodes]
    if len(set(names)) != len(names):
        raise InputError("Two nodes in the cluster file have the same name.")
    for item in [*cluster.others, *cluster.runs]:
        if item.node not in names:
            raise InputError(f"The cluster file puts work on {item.node}, which is not in the list of nodes.")
    seen = set()
    for run in cluster.runs:
        if (run.group, run.index) in seen:
            raise InputError(f"There are two runs with index {run.index} in the cluster file.")
        seen.add((run.group, run.index))
        if run.ends <= run.started:
            raise InputError(f"Run {run.index} ({run.part}) ends before it starts.")
        if run.started > cluster.now:
            raise InputError(f"Run {run.index} ({run.part}) starts after now. List only running work.")
    return cluster
