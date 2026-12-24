"""What a manifest cannot say: how the service behaves, how busy it is, how the release goes wrong."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Facts(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    rps_per_pod: float = Field(gt=0, le=100_000)
    pull_s: int = Field(default=4, ge=1, le=600)
    boot_s: int = Field(ge=0, le=900)
    warm_s: int = Field(default=0, ge=0, le=900)
    cold_percent: float = Field(default=25, ge=1, le=100)
    warm_path: str = Field(default="", max_length=200)
    on_sigterm: Literal["drain", "exit"] = "drain"
    slow_s: int = Field(default=0, ge=0, le=900)
    slow_percent: float = Field(default=0, ge=0, le=100)
    propagation_s: int = Field(default=5, ge=0, le=120)
    db_pool: int = Field(default=0, ge=0, le=1000)
    db_max: int = Field(default=0, ge=0, le=100_000)
    db_other: int = Field(default=0, ge=0, le=100_000)
    accept_failed: int = Field(default=0, ge=0, le=1_000_000)
    traffic: list[Annotated[float, Field(ge=0, le=1_000_000)]] = Field(
        default_factory=lambda: [100.0] * 24, min_length=24, max_length=24
    )


class Release(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    outcome: Literal["healthy", "never_ready", "errors"] = "healthy"
    error_percent: float = Field(default=30, ge=1, le=100)
    rollback: bool = True
    threshold_percent: float = Field(default=5, gt=0, le=100)
    window_s: int = Field(default=60, ge=10, le=900)
    rollback_takes_s: int = Field(default=20, ge=1, le=600)
