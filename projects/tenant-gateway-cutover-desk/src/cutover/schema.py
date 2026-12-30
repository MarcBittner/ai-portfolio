from pydantic import BaseModel, Field, model_validator

NAME = r"^[a-z0-9][a-z0-9-]{0,30}$"


class Pool(BaseModel):
    name: str = Field(pattern=NAME)
    model: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,60}$")
    external: bool = False
    min_replicas: int = Field(ge=0, le=64)
    max_replicas: int = Field(ge=0, le=64)
    tokens_per_s: float = Field(gt=0, le=100_000)
    startup_min: int = Field(ge=0, le=30)
    usd_per_replica_hour: float = Field(ge=0, le=1000)
    usd_per_m_tokens: float = Field(ge=0, le=1000)

    @model_validator(mode="after")
    def bounds(self):
        if self.min_replicas > self.max_replicas:
            raise ValueError(f"{self.name}: minimum replicas is above the maximum")
        return self


class Tenant(BaseModel):
    name: str = Field(pattern=NAME)
    restricted: bool = False
    priority: int = Field(ge=1, le=9)
    requests_per_min: float = Field(ge=0, le=100_000)
    input_tokens: int = Field(ge=1, le=200_000)
    output_tokens: int = Field(ge=1, le=50_000)
    rpm_limit: int = Field(ge=0, le=1_000_000)
    hour_token_budget: int = Field(ge=0, le=10_000_000_000)
    repeat_share: float = Field(ge=0, le=0.95)
    cache: bool = True
    route: list[str] = Field(min_length=1, max_length=6)


class Drill(BaseModel):
    pool: str
    replicas_lost: int = Field(ge=0, le=64)
    start_min: int = Field(ge=0, le=59)
    end_min: int = Field(ge=0, le=60)
    surge_tenant: str
    surge_factor: float = Field(ge=1, le=10)


class Scenario(BaseModel):
    pools: list[Pool] = Field(min_length=1, max_length=8)
    tenants: list[Tenant] = Field(min_length=1, max_length=10)
    drill: Drill
    enforce_data_boundary: bool = True

    @model_validator(mode="after")
    def references(self):
        pools = [p.name for p in self.pools]
        tenants = [t.name for t in self.tenants]
        if len(set(pools)) != len(pools) or len(set(tenants)) != len(tenants):
            raise ValueError("pool and tenant names must be unique")
        for tenant in self.tenants:
            unknown = [r for r in tenant.route if r not in pools]
            if unknown:
                raise ValueError(f"{tenant.name}: unknown pool in route: {', '.join(unknown)}")
        if self.drill.pool not in pools or self.drill.surge_tenant not in tenants:
            raise ValueError("the drill names a pool or tenant that does not exist")
        return self
