"""The route table and what it runs on: providers, routes and their traffic, prices, and today's weights."""
import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Id = Annotated[str, Field(min_length=1, max_length=40, pattern=r"^[\w .:-]+$")]
Money = Annotated[float, Field(ge=0, le=100_000)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Provider(Strict):
    id: Id
    limit_ktpm: float = Field(gt=0, le=1e7)  # thousand tokens a minute, over all models
    keeps_prompts: bool = False


class Dedicated(Strict):
    id: Id
    provider: Id
    model: Id
    capacity_ktpm: float = Field(gt=0, le=1e7)
    cost_day: Money
    ttft_ms: float = Field(gt=0, le=600_000)


class Offer(Strict):
    provider: Id
    model: Id
    input: Money  # $ per million tokens
    cached: Money | None = None
    output: Money
    ttft_ms: float = Field(gt=0, le=600_000)


class Route(Strict):
    id: Id
    model: Id
    need: Literal["chat", "tools"]
    private: bool = False
    peak_ktpm: float = Field(gt=0, le=1e7)
    day_mtok: float = Field(gt=0, le=1e7)
    input_share: float = Field(ge=0, le=1)
    cache_hit: float = Field(ge=0, le=1)
    price_input: Money
    price_output: Money
    max_ttft_ms: float = Field(gt=0, le=600_000)
    weights: dict[Id, float]
    fallbacks: list[Id] = Field([], max_length=8)


class Catalog(Strict):
    providers: list[Provider] = Field(min_length=2, max_length=10)
    dedicated: list[Dedicated] = Field([], max_length=10)
    offers: list[Offer] = Field(max_length=300)
    routes: list[Route] = Field(min_length=1, max_length=40)

    @model_validator(mode="after")
    def whole(self):
        def once(kind, ids):
            twice = {i for i in ids if ids.count(i) > 1}
            if twice:
                raise ValueError(f"{kind} listed twice: {', '.join(sorted(map(str, twice)))}")
        once("target", [p.id for p in self.providers] + [d.id for d in self.dedicated])
        once("route", [r.id for r in self.routes])
        once("offer", [f"{o.provider} for {o.model}" for o in self.offers])
        providers = {p.id for p in self.providers}
        for x in [*self.dedicated, *self.offers]:
            if x.provider not in providers:
                raise ValueError(f"{x.provider} has an offer but is not in providers")
        for r in self.routes:
            if abs(sum(r.weights.values()) - 100) > 0.5 or any(not 0 <= w <= 100 for w in r.weights.values()):
                raise ValueError(f"the weights of {r.id} must add up to 100")
            for t in [*r.weights, *r.fallbacks]:
                if not self.serves(t, r.model):
                    raise ValueError(f"{r.id} is sent to {t}, which has no offer for {r.model}")
        return self

    def serves(self, target: str, model: str):
        return next((d for d in self.dedicated if d.id == target and d.model == model), None) or \
            next((o for o in self.offers if o.provider == target and o.model == model), None)

    def home(self, target: str) -> str:
        """A dedicated endpoint goes down with the provider that runs it."""
        return next((d.provider for d in self.dedicated if d.id == target), target)

    def targets(self) -> list[str]:
        return [d.id for d in self.dedicated] + [p.id for p in self.providers]

    def limit(self, target: str) -> float:
        return next((d.capacity_ktpm for d in self.dedicated if d.id == target), None) or \
            next(p.limit_ktpm for p in self.providers if p.id == target)


DATA = Path(__file__).parent / "data"


def sample() -> Catalog:
    return Catalog.model_validate_json((DATA / "catalog.json").read_text())


def recordings() -> dict:
    return json.loads((DATA / "recordings.json").read_text())
