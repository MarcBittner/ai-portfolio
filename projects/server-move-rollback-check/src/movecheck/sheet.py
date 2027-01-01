"""The move sheet: what a person has to say, because no file on the server knows it."""

import re
from datetime import datetime
from ipaddress import ip_network
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, IPvAnyAddress, IPvAnyNetwork, ValidationError, field_validator

from .clock import Step
from .errors import InputError
from .scan import NAME

CHECK = re.compile(rf"({NAME}):(\d{{1,5}})(?:@([0-9a-fA-F.:]+))?")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _when(value):
    if isinstance(value, str):
        try:
            value = datetime.strptime(value.strip(), "%Y-%m-%d %H:%M")
        except ValueError:
            value = None
    if isinstance(value, datetime) and 2000 <= value.year < 2100:
        return value.replace(tzinfo=None)
    raise ValueError("write it as 2027-01-16 22:00")


class OldServer(Strict):
    name: str = Field(min_length=1, max_length=100)
    address: IPvAnyAddress
    switched_off: datetime
    _when = field_validator("switched_off", mode="before")(_when)


def _names(value):
    if not isinstance(value or {}, dict):
        raise ValueError("write one 'name: address' a line")
    for name in value or {}:
        if not re.fullmatch(NAME, str(name)):
            raise ValueError(f"{str(name)[:60]!r} is not a host name")
    return {str(name).lower(): address for name, address in (value or {}).items()}


class NewServer(Strict):
    address: IPvAnyAddress
    reaches: list[IPvAnyNetwork] = Field(min_length=1, max_length=100)
    takes_over: list[str] = Field(default=[], max_length=200)
    hosts: dict[str, IPvAnyAddress] = {}
    security_groups: list[str] | None = None
    _names = field_validator("hosts", mode="before")(_names)


class Window(Strict):
    start: datetime
    end: datetime
    _when = field_validator("start", "end", mode="before")(_when)


class Check(BaseModel):
    host: str
    port: int
    address: IPvAnyAddress | None = None


class Sheet(Strict):
    application: str = Field(min_length=1, max_length=120)
    old_server: OldServer
    new_server: NewServer
    company_dns: dict[str, IPvAnyAddress] = {}
    documented: list[str] = Field(default=[], max_length=2000)
    smoke_checks: list[Check] = Field(default=[], max_length=2000)
    date_order: Literal["mdy", "dmy"] = "mdy"
    window: Window
    steps: list[Step] = Field(min_length=1, max_length=60)
    _names = field_validator("company_dns", mode="before")(_names)

    @field_validator("documented", "smoke_checks", mode="before")
    @classmethod
    def _lists(cls, value, info):
        value = value or []
        if info.field_name == "documented" or not isinstance(value, list):
            return value
        checks = []
        for entry in value:
            match = CHECK.fullmatch(str(entry))
            if not match:
                raise ValueError(f"{str(entry)[:60]!r} is not host:port or host:port@address")
            checks.append({"host": match[1].lower(), "port": int(match[2]), "address": match[3]})
        return checks

    def reachable(self):
        return [ip_network(str(net)) for net in self.new_server.reaches]


class Loader(yaml.SafeLoader):
    """A few aliases can unfold into millions of values, so there are none."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise InputError("Aliases (*name) are not accepted here.", self.peek_event().start_mark.line + 1)
        return super().compose_node(parent, index)


def read_sheet(text: str) -> Sheet:
    if not text.strip():
        raise InputError("The move sheet is empty. It holds the addresses, the window and the steps.")
    try:
        data = yaml.load(text, Loader)  # noqa: S506
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        problem = getattr(error, "problem", None) or "a character that is not allowed"
        raise InputError(f"Not valid YAML: {problem}.", mark.line + 1 if mark else None) from None
    except (RecursionError, ValueError):
        raise InputError("Not valid YAML: nested too deep, or a date that does not exist.") from None
    if not isinstance(data, dict):
        raise InputError("The move sheet needs named parts such as window: and steps:.", 1)
    try:
        sheet = Sheet.model_validate(data)
    except ValidationError as error:
        first = error.errors()[0]
        where = " > ".join(str(p + 1) if isinstance(p, int) else str(p) for p in first["loc"])
        raise InputError(f"{where}: {first['msg'].removeprefix('Value error, ')}.", _line(text, first["loc"])) from None
    if sheet.window.end <= sheet.window.start:
        raise InputError("The window ends before it starts.", _line(text, ("window", "end")))
    if sum(s.decision for s in sheet.steps) > 1:
        raise InputError("Mark one step only with decision: true.", _line(text, ("steps",)))
    return sheet


def _find(text: str, path):
    """The YAML node at a path, and how much of the path exists."""
    node = yaml.compose(text, Loader)
    for depth, key in enumerate(path):
        if isinstance(node, yaml.MappingNode):
            child = next((v for k, v in node.value if k.value == key), None)
        elif isinstance(node, yaml.SequenceNode) and isinstance(key, int) and key < len(node.value):
            child = node.value[key]
        else:
            child = None
        if child is None:
            return node, depth
        node = child
    return node, len(path)


def _line(text, path):
    return _find(text, path)[0].start_mark.line + 1


def put(text: str, path, value: str) -> str:
    """Replace one value in the text and leave every comment where it is."""
    node, _ = _find(text, path)
    return text[: node.start_mark.index] + value + text[node.end_mark.index :]


def add(text: str, path, entries: list[str]) -> str:
    """Add entries at the top of a list or mapping; `path` may be missing in its parent."""
    node, depth = _find(text, path)
    if depth < len(path):
        return add(text, path[:-1], [f"{path[-1]}: {{}}"]) if depth == len(path) - 1 else text
    at = node.start_mark.index
    if isinstance(node, yaml.ScalarNode):
        return text[:at] + "{" + ", ".join(entries) + "}" + text[node.end_mark.index :]
    dash = "- " if isinstance(node, yaml.SequenceNode) else ""
    if node.flow_style:
        joined = ", ".join(entries) + (", " if node.value else "")
        return text[: at + 1] + joined + text[at + 1 :]
    return text[:at] + "".join(f"{dash}{entry}\n{' ' * node.start_mark.column}" for entry in entries) + text[at:]
