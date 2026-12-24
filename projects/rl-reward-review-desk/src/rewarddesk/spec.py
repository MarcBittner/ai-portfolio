"""A submission: task prompt, seeded database, tools, reference solution, grader checks and recorded agent runs."""
import hashlib
import json
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

SAMPLE_DIR = Path(__file__).parent / "samples"
MAX_BYTES = 200_000

Scalar = str | int | float | None
Name = Annotated[str, Field(pattern=r"^[A-Za-z0-9_.-]{1,40}$")]
Sql = Annotated[str, Field(min_length=1, max_length=4000)]


class SpecError(ValueError):
    pass


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Tool(Strict):
    name: Name
    about: str = Field(default="", max_length=400)
    params: list[Annotated[str, Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]{0,39}$")]] = Field(default=[], max_length=12)
    sql: list[Sql] = Field(min_length=1, max_length=8)

    @field_validator("sql", mode="before")
    @classmethod
    def as_list(cls, v):
        return [v] if isinstance(v, str) else v


class Step(Strict):
    tool: str = Field(max_length=80)
    args: dict[str, Scalar] = {}
    env_error: str | None = Field(default=None, max_length=300)


class Reference(Strict):
    steps: list[Step] = Field(max_length=30)
    answer: str | None = Field(default=None, max_length=4000)


class Run(Reference):
    id: Name
    agent: str = Field(min_length=1, max_length=40)
    steps: list[Step] = Field(max_length=60)


class Check(Strict):
    id: Name
    kind: Literal["goal", "guard"] = "goal"
    weight: float = Field(default=1.0, gt=0, le=1000)
    sql: Sql


class Submission(Strict):
    title: str = Field(min_length=1, max_length=120)
    prompt: str = Field(min_length=1, max_length=8000)
    seed: str = Field(min_length=1, max_length=60_000)
    tools: list[Tool] = Field(min_length=1, max_length=30)
    free_text: list[Annotated[str, Field(pattern=r"^\w+\.\w+$")]] = Field(default=[], max_length=20)
    reference: Reference
    checks: list[Check] = Field(min_length=1, max_length=20)
    pass_at: float = Field(default=1.0, gt=0, le=1)
    solve_band: tuple[float, float] = (0.1, 0.9)
    min_runs: int = Field(default=5, ge=1, le=60)
    runs: list[Run] = Field(min_length=1, max_length=60)

    @model_validator(mode="after")
    def consistent(self):
        for what, names in (("tool name", [t.name for t in self.tools]), ("check id", [c.id for c in self.checks]),
                            ("run id", [r.id for r in self.runs])):
            twice = sorted({n for n in names if names.count(n) > 1})
            if twice:
                raise ValueError(f"{what} used twice: {', '.join(twice)}")
        low, high = self.solve_band
        if not 0 <= low < high <= 1:
            raise ValueError("solve_band needs two numbers between 0 and 1, low then high")
        return self


PLAIN = {
    "missing": "is missing", "extra_forbidden": "is not a known field", "string_too_short": "must not be empty",
    "too_short": "must not be empty", "string_type": "must be text", "dict_type": "must be a set of named fields",
    "model_type": "must be a set of named fields", "list_type": "must be a list",
}


def plain(error: dict) -> str:
    """Pydantic's messages speak to programmers. These speak to the person who wrote the file."""
    if error["type"] == "string_pattern_mismatch" and error["loc"][-1] == "id":
        return "use 1 to 40 letters, digits, dots, dashes or underscores"
    return PLAIN.get(error["type"]) or error["msg"].removeprefix("Value error, ").replace("Input should be", "must be")


def validate(data) -> dict:
    if not isinstance(data, dict):
        raise SpecError("A submission is a set of named fields: title, prompt, seed, tools, reference, checks, runs")
    try:
        return Submission.model_validate(data).model_dump()
    except ValidationError as e:
        first = e.errors()[0]
        where = "".join(f"[{p + 1}]" if isinstance(p, int) else f".{p}" for p in first["loc"]
                        if p not in ("str", "int", "float")).lstrip(".")
        more = f" ({e.error_count() - 1} more)" if e.error_count() > 1 else ""
        raise SpecError(f"{where + ': ' if where else ''}{plain(first)}{more}") from None


class NoAliasLoader(yaml.SafeLoader):
    # Aliases let a few lines of YAML expand to gigabytes.
    def compose_node(self, parent, index):
        if self.check_event(yaml.events.AliasEvent):
            raise SpecError("YAML aliases (*name) are not supported")
        return super().compose_node(parent, index)


def parse_yaml(text: str) -> dict:
    if len(text.encode()) > MAX_BYTES:
        raise SpecError(f"The submission is larger than {MAX_BYTES // 1000} KB")
    try:
        data = yaml.load(text, Loader=NoAliasLoader)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        line = f"line {mark.line + 1}: " if mark else ""
        raise SpecError(f"Not valid YAML, {line}{getattr(e, 'problem', None) or 'unreadable'}") from None
    except (RecursionError, ValueError) as e:
        if isinstance(e, SpecError):
            raise
        raise SpecError("Not valid YAML, nested too deeply or holding an impossible value") from None
    return validate(data)


class Dumper(yaml.SafeDumper):
    def ignore_aliases(self, data):
        return True


Dumper.add_representer(str, lambda d, s: d.represent_scalar(
    "tag:yaml.org,2002:str", s, style="|" if "\n" in s else None))


def to_yaml(value) -> str:
    return yaml.dump(value, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=110)


def slim(spec: dict) -> dict:
    """Drop the empty fields that validation filled in, so exported YAML reads like what was sent."""
    out = json.loads(json.dumps(spec))
    for run in [out["reference"], *out["runs"]]:
        if run.get("answer") is None:
            run.pop("answer", None)
        for step in run["steps"]:
            if step.get("env_error") is None:
                step.pop("env_error", None)
    for run in out["runs"]:
        steps, answer = run.pop("steps"), run.pop("answer", None)
        run["steps"] = steps
        if answer is not None:
            run["answer"] = answer
    return out


def fingerprint(spec: dict) -> str:
    """What an agent sees. Checks are left out: a new grader can score old runs, a new prompt cannot."""
    seen = json.dumps([spec["prompt"], spec["seed"], spec["tools"]], sort_keys=True)
    return hashlib.sha256(seen.encode()).hexdigest()[:12]


def sample_names() -> list[str]:
    return sorted(p.stem for p in SAMPLE_DIR.glob("*.yaml"))


def load_sample(name: str) -> dict:
    if name not in sample_names():
        raise SpecError("No such sample")
    return parse_yaml((SAMPLE_DIR / f"{name}.yaml").read_text())
