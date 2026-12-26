"""A design file: the parts of one AI system, what they hold, and the flows between them."""
from copy import deepcopy
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, field_validator, model_validator

MAX_TEXT, MAX_PARTS, MAX_FLOWS = 20_000, 40, 80
PERSONAL = {"contact", "purchases", "candidate"}
Id = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,29}$")]
Short = Annotated[str, StringConstraints(max_length=60)]
Data = Literal["public", "internal", "contact", "purchases", "candidate"]
Mark = Literal["masked", "consent", "fixed_fields", "person_approves", "needs_personal"]
Test = Literal["quality", "attack", "bias", "leak"]

ALLOWED = {
    "text": {"written_by", "holds"},
    "data": {"holds"},
    "model": {"vendor", "version", "prompt", "task"},
    "rule": set(),
    "action": {"effect", "limit", "recipient", "use", "per_week", "vendor"},
    "copy": {"keep_days"},
}


class DesignError(ValueError):
    pass


class Part(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=False)
    kind: Literal["text", "data", "model", "rule", "action", "copy"]
    name: Short = ""
    written_by: Literal["customer", "staff", "stranger"] | None = None
    holds: list[Data] = Field(default_factory=list, max_length=5)
    vendor: Short | None = None
    version: Short | None = None
    prompt: Short | None = None
    task: Literal["write", "sort", "calculate"] | None = None
    effect: Literal["answer", "send", "write", "money", "decide"] | None = None
    limit: float | None = Field(None, ge=0, le=1e9)
    recipient: Literal["any", "on_file"] | None = None
    use: Literal["service", "marketing"] | None = None
    per_week: float | None = Field(None, ge=0, le=1e8)
    keep_days: int | None = Field(None, ge=0, le=100_000)
    replicas: int | None = Field(None, ge=0, le=10_000)
    about: Annotated[str, StringConstraints(max_length=300)] | None = None

    @model_validator(mode="after")
    def fits_its_kind(self):
        given = self.model_fields_set - {"kind", "name", "about", "replicas"}
        wrong = given - ALLOWED[self.kind]
        if wrong:
            raise ValueError(f"a {self.kind} has no field {', '.join(sorted(wrong))}")
        need = {"model": ["vendor", "version", "prompt"], "text": ["written_by"], "action": ["effect"]}.get(self.kind, [])
        if self.kind == "action" and self.effect not in (None, "answer"):
            need = [*need, "per_week"]
        lacks = [n for n in need if getattr(self, n) is None]
        if lacks:
            raise ValueError(f"needs the field {', '.join(lacks)}")
        if self.kind == "model":
            self.task = self.task or "write"
        if self.kind == "action" and self.effect != "answer":
            self.recipient = self.recipient or "any"
            self.use = self.use or "service"
        self.holds = sorted(set(self.holds))
        return self


class Flow(BaseModel):
    src: Id
    dst: Id
    marks: list[Mark] = Field(default_factory=list, max_length=5)

    @field_validator("marks")
    @classmethod
    def in_order(cls, v):
        return sorted(set(v))


class Design(BaseModel):
    model_config = ConfigDict(extra="forbid")
    system: Annotated[str, StringConstraints(min_length=1, max_length=80)]
    owner: Short = ""
    off_switch: bool = False
    parts: dict[Id, Part] = Field(min_length=1, max_length=MAX_PARTS)
    flows: list[Flow] = Field(default_factory=list, max_length=MAX_FLOWS)
    tests: dict[Test, Annotated[float, Field(ge=0, le=1)]] = Field(default_factory=dict)

    @field_validator("flows", mode="before")
    @classmethod
    def read_flows(cls, v):
        out = []
        for item in v or []:
            marks = []
            if isinstance(item, dict) and len(item) == 1:
                item, marks = next(iter(item.items()))
            ends = [e.strip() for e in item.split(">")] if isinstance(item, str) else []
            if len(ends) != 2:
                raise ValueError(f"write a flow as \"a > b\", not {str(item)[:40]!r}")
            out.append({"src": ends[0], "dst": ends[1], "marks": marks or []})
        return out

    @model_validator(mode="after")
    def flows_meet_parts(self):
        seen = set()
        for f in self.flows:
            for end in (f.src, f.dst):
                if end not in self.parts:
                    raise ValueError(f"the flow {f.src} > {f.dst} names {end}, which is not in parts")
            if f.src == f.dst or (f.src, f.dst) in seen:
                raise ValueError(f"the flow {f.src} > {f.dst} is listed twice or leads to itself")
            seen.add((f.src, f.dst))
        return self

    def called(self, part_id: str) -> str:
        p = self.parts.get(part_id)
        return (p.name if p else "") or part_id


class _Loader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent) or getattr(self.peek_event(), "anchor", None):
            raise DesignError("YAML alias names (& and *) are not allowed here. Write each part in full.")
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        keys = [k.value for k, _ in node.value] if isinstance(node, yaml.MappingNode) else []
        for k in keys:
            if keys.count(k) > 1:
                raise DesignError(f"Line {node.start_mark.line + 1}: {str(k)[:40]} is written twice.")
        return super().construct_mapping(node, deep)


def load(text: str) -> Design:
    if len(text) > MAX_TEXT:
        raise DesignError("The file is over 20,000 characters.")
    if not text.strip():
        raise DesignError("The design file is empty.")
    try:
        raw = yaml.load(text, _Loader)  # noqa: S506  a SafeLoader with aliases and double keys refused
    except yaml.MarkedYAMLError as e:
        line = f" at line {e.problem_mark.line + 1}" if e.problem_mark else ""
        raise DesignError(f"This is not valid YAML{line}: {e.problem or 'cannot be read'}.") from e
    except RecursionError as e:
        raise DesignError("The file is nested too deep.") from e
    except (yaml.YAMLError, ValueError) as e:
        if isinstance(e, DesignError):
            raise
        raise DesignError("This is not valid YAML.") from e
    if not isinstance(raw, dict):
        raise DesignError("The file must begin with system: and list parts: and flows:.")
    try:
        return Design.model_validate(raw)
    except ValidationError as e:
        lines = []
        for err in e.errors()[:3]:
            where = " / ".join(str(x) for x in err["loc"] if x != "[key]")
            what = err["msg"].removeprefix("Value error, ")
            lines.append(f"{where}: {what}" if where else what)
        more = f" ({e.error_count() - 3} more)" if e.error_count() > 3 else ""
        raise DesignError(". ".join(lines)[:600] + "." + more) from e


def dump(d: Design) -> str:
    """The file format again, one line per part."""
    def flow_line(value):
        return yaml.safe_dump(value, default_flow_style=True, width=10_000, sort_keys=False, allow_unicode=True).strip()

    lines = [f"system: {_scalar(d.system)}"]
    if d.owner:
        lines.append(f"owner: {_scalar(d.owner)}")
    lines.append(f"off_switch: {str(d.off_switch).lower()}")
    lines.append("parts:")
    for k, p in d.parts.items():
        fields = {a: _plain(v) for a, v in p.model_dump(exclude_none=True).items() if v not in ("", [])}
        lines.append(f"  {k}: {flow_line(fields)}")
    if d.flows:
        lines.append("flows:")
        lines += [f"  - {f.src} > {f.dst}" + (f": [{', '.join(f.marks)}]" if f.marks else "") for f in d.flows]
    if d.tests:
        lines.append(f"tests: {flow_line(dict(d.tests))}")
    return "\n".join(lines) + "\n"


def _plain(v):
    return int(v) if isinstance(v, float) and v.is_integer() else v


def _scalar(v: str) -> str:
    return yaml.safe_dump(v, width=10_000, allow_unicode=True).removesuffix("\n").removesuffix("\n...")


def clone(d: Design) -> Design:
    return d.model_copy(update={"parts": {k: p.model_copy() for k, p in d.parts.items()},
                                "flows": [f.model_copy() for f in d.flows], "tests": deepcopy(d.tests)})
