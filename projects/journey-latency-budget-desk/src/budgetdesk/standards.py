"""The written standards: what each journey promises, what each step may use and needs, which models are proven."""
import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .traces import BadInput

MAX_CHARS = 60_000


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Journey(Strict):
    name: str = Field(min_length=1, max_length=80)
    root: str
    promise_ms: float = Field(gt=0, le=86_400_000)
    on_time_pct: float = Field(default=95, ge=50, le=99.99)
    max_handover_pct: float = Field(default=100, ge=0, le=100)
    max_cost_usd: float | None = Field(default=None, gt=0)


class Step(Strict):
    step: str
    budget_ms: float | None = Field(default=None, gt=0)
    needs: list[str] | None = None


class Model(Strict):
    name: str
    usd_per_m_input: float = Field(ge=0)
    usd_per_m_output: float = Field(ge=0)
    first_token_ms: float = Field(ge=0)
    tokens_per_s: float = Field(gt=0)


class Slice(Strict):
    name: str
    passed: int = Field(ge=0)
    cases: int = Field(gt=0)

    @model_validator(mode="after")
    def counted(self):
        if self.passed > self.cases:
            raise ValueError("passed is more than cases")
        return self


class Quality(Strict):
    task: str
    model: str
    bar_pct: float = Field(gt=0, lt=100)
    slices: list[Slice] = Field(min_length=1)


class Standards(Strict):
    journeys: list[Journey] = Field(min_length=1, max_length=20)
    steps: list[Step] = []
    models: list[Model] = []
    quality: list[Quality] = []

    @model_validator(mode="after")
    def unique(self):
        for label, keys in (("journey name", [j.name for j in self.journeys]),
                            ("journey root", [j.root for j in self.journeys]),
                            ("step", [s.step for s in self.steps]), ("model", [m.name for m in self.models]),
                            ("quality result", [f"{q.task} on {q.model}" for q in self.quality])):
            twice = sorted({k for k in keys if keys.count(k) > 1})
            if twice:
                raise ValueError(f"the {label} {twice[0]!r} is listed twice")
        return self


def load(text: str) -> Standards:
    if len(text) > MAX_CHARS:
        raise BadInput(f"The standards file is over {MAX_CHARS:,} characters.")
    try:
        # Aliases let a few lines expand to gigabytes, and a standards file has no use for them.
        if any(isinstance(e, yaml.AliasEvent) for e in yaml.parse(text, yaml.SafeLoader)):
            raise BadInput("The standards file uses YAML aliases (*name). Write the values out.")
        raw = yaml.safe_load(text)
    except (yaml.YAMLError, RecursionError, ValueError) as e:
        if isinstance(e, BadInput):
            raise
        mark = getattr(e, "problem_mark", None)
        line = f" near line {mark.line + 1}" if mark else ""
        raise BadInput(f"The standards file is not valid YAML{line}.") from None
    if not isinstance(raw, dict):
        raise BadInput("The standards file must have the sections journeys, steps, models and quality.")
    try:
        return Standards.model_validate(raw)
    except ValidationError as e:
        first = e.errors()[0]
        where = " > ".join(str(p + 1) if isinstance(p, int) else p for p in first["loc"])
        raise BadInput(f"Standards file, {where or 'whole file'}: {first['msg']}.") from None
