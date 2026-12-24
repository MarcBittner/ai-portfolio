"""The review file: everything the decision depends on. The browser holds it; the server only checks and computes."""
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Precision = Literal["fp16", "fp8", "int4", "hosted"]
Tier = Literal[1, 2, 3]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Model(Strict):
    id: Name
    name: Name
    params_b: float = Field(gt=0, le=2000)
    kv_bytes_per_token: int = Field(gt=0, le=10**8)
    hosted: bool = False
    usd_per_m_in: float = Field(0, ge=0, le=1000)
    usd_per_m_out: float = Field(0, ge=0, le=1000)


class Gpu(Strict):
    id: Name
    memory_gb: float = Field(gt=0, le=2000)
    nodes: int = Field(ge=0, le=500)
    per_node: int = Field(8, ge=1, le=16)
    rent_usd_hour: float = Field(ge=0, le=1000)


class LoadTest(Strict):
    """One measured replica: step time is base + per_seq x running requests."""
    model: Name
    precision: Precision
    gpu: Name
    gpus: int = Field(ge=1, le=16)
    step_base_ms: float = Field(gt=0, le=10_000)
    step_per_seq_ms: float = Field(gt=0, le=1000)
    prefill_tok_s: float = Field(gt=0, le=10**7)


class Setup(Strict):
    model: Name
    precision: Precision
    gpu: Name | None = None
    context: int = Field(ge=256, le=2_000_000)
    cache: bool = False
    signed_on: date | None = None


class Group(Strict):
    name: Name
    passed: int = Field(ge=0, le=10**7)
    total: int = Field(ge=1, le=10**7)

    @model_validator(mode="after")
    def within(self):
        if self.passed > self.total:
            raise ValueError(f"{self.name}: {self.passed} passed is more than {self.total} cases")
        return self


class Result(Strict):
    """Test counts for one model, precision and context length. The GPU type and the cache do not change answers."""
    model: Name
    precision: Precision
    context: int
    groups: list[Group] = Field(min_length=1, max_length=12)
    guardrail: Group


class Traffic(Strict):
    peak_rps: float = Field(gt=0, le=100_000)
    load_factor: float = Field(0.35, gt=0, le=1)
    prompt: int = Field(ge=1, le=2_000_000)
    prompt_p95: int = Field(ge=1, le=2_000_000)
    output: int = Field(ge=1, le=200_000)
    prefix: int = Field(0, ge=0, le=2_000_000)

    @model_validator(mode="after")
    def ordered(self):
        if self.prompt_p95 < self.prompt:
            raise ValueError("the long prompt (95th percentile) is shorter than the typical prompt")
        if self.prefix > self.prompt:
            raise ValueError("the shared prefix is longer than the typical prompt")
        return self


class Asked(Strict):
    gpu: Name
    count: int = Field(ge=0, le=10_000)


class Product(Strict):
    id: Name
    name: Name
    owner: Name
    stage: Literal["live", "launch"]
    tier: Tier
    data: Literal["customer", "internal"]
    asked: Asked
    traffic: Traffic
    first_word_ms: float = Field(gt=0, le=600_000)
    gap_ms: float = Field(gt=0, le=60_000)
    value_per_week: int = Field(0, ge=0, le=10**9)
    floor_pct: float = Field(ge=0, le=100)
    setups: list[Setup] = Field(min_length=1, max_length=10)
    results: list[Result] = Field(default_factory=list, max_length=20)
    hold: str | None = Field(None, max_length=120)


class Hours(Strict):
    """Review hours by risk tier 1, 2, 3."""
    first: tuple[int, int, int]
    model: tuple[int, int, int]
    precision: tuple[int, int, int]
    context: tuple[int, int, int]
    gpu: tuple[int, int, int]
    cache: tuple[int, int, int]
    renewal: tuple[int, int, int]


class Policy(Strict):
    overall_margin: float = Field(gt=0, le=50)
    group_margin: float = Field(gt=0, le=50)
    guardrail_margin: float = Field(gt=0, le=50)
    signoff_days: tuple[int, int, int]
    hours: Hours


class Limits(Strict):
    review_hours: int = Field(ge=0, le=10_000)
    outside_spend: int = Field(ge=0, le=10**9)


class Review(Strict):
    as_of: date
    limits: Limits
    gpus: list[Gpu] = Field(min_length=1, max_length=8)
    models: list[Model] = Field(min_length=1, max_length=30)
    load_tests: list[LoadTest] = Field(max_length=200)
    policy: Policy
    products: list[Product] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def linked(self):
        for what, ids in (("GPU", [g.id for g in self.gpus]), ("model", [m.id for m in self.models]),
                          ("product", [p.id for p in self.products])):
            if len(set(ids)) != len(ids):
                raise ValueError(f"two entries share the same {what} id")
        gpus, models = {g.id for g in self.gpus}, {m.id: m for m in self.models}
        for p in self.products:
            if p.asked.gpu not in gpus:
                raise ValueError(f"{p.name}: unknown GPU {p.asked.gpu}")
            for s in p.setups:
                if s.model not in models:
                    raise ValueError(f"{p.name}: unknown model {s.model}")
                if models[s.model].hosted != (s.precision == "hosted"):
                    raise ValueError(f"{p.name}: precision 'hosted' belongs to outside models only")
                if not models[s.model].hosted and s.gpu not in gpus:
                    raise ValueError(f"{p.name}: unknown GPU {s.gpu}")
            if models[p.setups[0].model].hosted:
                raise ValueError(f"{p.name}: the first setup is the reference and must run on your own GPUs")
            base = next((r for r in p.results if key(r) == key(p.setups[0])), None)
            for r in p.results:
                names = [g.name for g in r.groups]
                if len(set(names)) != len(names):
                    raise ValueError(f"{p.name}: a group appears twice in one test result")
                if base and set(names) != {g.name for g in base.groups}:
                    raise ValueError(f"{p.name}: test results must cover the same groups as the reference setup")
            if len({key(r) for r in p.results}) != len(p.results):
                raise ValueError(f"{p.name}: two test results for the same model, precision and context")
        return self


def key(x: Setup | Result) -> tuple[str, str, int]:
    return x.model, x.precision, x.context
