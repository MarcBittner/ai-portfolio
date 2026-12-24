from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Users = Annotated[int, Field(ge=0, le=5_000_000)]
Minutes = Annotated[int, Field(ge=0, le=2880)]
FixKind = Literal[
    "members", "lease", "snat", "vip_limit", "max_users", "cert", "waf", "irule", "virtual_disabled"
]

FIX_MINUTES: dict[str, int] = {
    "members": 4, "lease": 20, "snat": 10, "vip_limit": 3, "max_users": 3,
    "cert": 6, "waf": 8, "irule": 5, "virtual_disabled": 1,
}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class WafException(Strict):
    by: Text
    minutes: Minutes


class Service(Strict):
    id: Annotated[str, StringConstraints(pattern=r"^[a-z0-9_-]{1,40}$")]
    label: Text
    virtual: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    east_users: Users
    west_users: Users = 0
    failing_pct: Annotated[float, Field(ge=0, le=100)]
    signins_per_min: Annotated[int, Field(ge=1, le=1_000_000)]
    sessions_per_server: Annotated[int, Field(ge=1, le=5_000_000)] | None = None
    licence: Users | None = None
    conns_per_user: Annotated[float, Field(gt=0, le=10_000)] = 1
    sla_minutes: Minutes = 120
    needs: Annotated[list[str], Field(max_length=5)] = []
    waf_exception: WafException | None = None
    pinned: bool = False


class Scenario(Strict):
    title: Text = "Incident"
    east_name: Text = "East"
    west_name: Text = "West"
    now: datetime
    elapsed: Minutes
    repair: Annotated[int, Field(ge=1, le=2880)]
    approval: Annotated[int, Field(ge=0, le=240)] = 5
    dns: Annotated[int, Field(ge=0, le=240)] = 2
    engineers: Annotated[int, Field(ge=1, le=8)] = 2
    min_saving_pct: Annotated[int, Field(ge=0, le=100)] = 10
    fix_minutes: dict[FixKind, Annotated[int, Field(ge=0, le=480)]] = {}
    services: Annotated[list[Service], Field(min_length=1, max_length=6)]
    east_conf: Annotated[str, Field(max_length=1_400_000)]
    west_conf: Annotated[str, Field(max_length=1_400_000)]


class FixRequest(Strict):
    scenario: Scenario
    fix_id: str


class ReadingRequest(Strict):
    scenario: Scenario
    service: str
    minutes: Annotated[int, Field(ge=1, le=2880)]
    connected: Users
    failing_pct: Annotated[float, Field(ge=0, le=100)] = 0


class ConfRequest(Strict):
    conf: Annotated[str, Field(max_length=1_400_000)]
