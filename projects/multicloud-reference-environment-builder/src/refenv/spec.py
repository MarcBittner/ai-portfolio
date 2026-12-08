"""The one input the whole pipeline hangs off: a small service spec."""

from __future__ import annotations

import re

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

MAX_BYTES = 20_000
CLOUDS = ("aws", "gcp", "azure")
SECRET_WORDS = re.compile(r"(PASSWORD|SECRET|TOKEN|API_?KEY|PRIVATE)", re.I)


class SpecError(ValueError):
    pass


class Service(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=r"^[a-z][a-z0-9-]{2,30}$")
    image: str = Field(min_length=3, max_length=200)
    tag: str = Field(default="", max_length=64)
    port: int = Field(default=8080, ge=1, le=65535)
    replicas: int = Field(default=2, ge=1, le=20)
    cpu_request: float = Field(default=0.25, gt=0, le=4)
    cpu_limit: float | None = Field(default=None, gt=0, le=8)
    mem_request_mb: int = Field(default=256, ge=32, le=16384)
    mem_limit_mb: int | None = Field(default=None, ge=32, le=32768)
    env: dict[str, str] = Field(default_factory=dict)
    secret_env: list[str] = Field(default_factory=list)
    health_path: str | None = None
    host: str = Field(default="", max_length=120)
    run_as_root: bool = False
    queue: bool = False
    storage_gb: int = Field(default=0, ge=0, le=500)
    slo: float = Field(default=99.9, ge=99.0, le=99.999)
    budget_usd: int = Field(default=1000, ge=50, le=100000)
    clouds: list[str] = Field(default_factory=lambda: list(CLOUDS), min_length=1)

    @field_validator("clouds")
    @classmethod
    def _clouds(cls, v: list[str]) -> list[str]:
        if any(c not in CLOUDS for c in v) or len(set(v)) != len(v):
            raise ValueError(f"clouds must be distinct values from {', '.join(CLOUDS)}")
        return [c for c in CLOUDS if c in v]


def parse(text: str) -> Service:
    if len(text.encode()) > MAX_BYTES:
        raise SpecError("spec too large")
    try:
        raw = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise SpecError(f"not valid YAML: {exc}") from exc
    if not isinstance(raw, dict):
        raise SpecError("spec must be a YAML mapping")
    try:
        return Service(**raw)
    except (ValidationError, TypeError) as exc:
        msgs = [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()] if isinstance(exc, ValidationError) else [str(exc)]
        raise SpecError("; ".join(msgs[:4])) from exc


def dump(s: Service) -> str:
    return yaml.safe_dump(s.model_dump(exclude_none=True), sort_keys=False)
