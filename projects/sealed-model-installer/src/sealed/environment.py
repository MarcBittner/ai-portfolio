"""Parse and validate the partner's environment document."""

from __future__ import annotations

from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .release import ENGINES, TASKS

MAX_BYTES = 20_000


class EnvError(ValueError):
    pass


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Network(_M):
    allow_egress: list[str] = Field(default_factory=list, max_length=50)
    internal_registry: str = ""


class Keys(_M):
    encryption_key_owner: Literal["partner", "vendor"]
    model_api_key_owner: Literal["partner", "vendor", "none"] = "none"


class Agreement(_M):
    may_leave: list[Literal["public-text", "assay-results", "compound-structures"]] = Field(default_factory=list)


class Install(_M):
    engines: list[str] = Field(min_length=1, max_length=10)
    tasks: dict[str, Literal["open-weight", "frontier"]]
    telemetry: bool = True
    license_check: Literal["online", "offline-file"] = "online"
    weights_from: Literal["bundle", "public-hub"] = "public-hub"
    vendor_access: Literal["none", "standing"] = "standing"


class Environment(_M):
    partner: str = Field(max_length=80)
    network: Network
    gpus_gb: list[int] = Field(min_length=1, max_length=32)
    keys: Keys
    agreement: Agreement = Field(default_factory=Agreement)
    install: Install
    altered_in_transfer: list[str] = Field(default_factory=list, max_length=10)


def parse(text: str) -> Environment:
    if len(text.encode()) > MAX_BYTES:
        raise EnvError("document too large")
    try:
        raw = yaml.safe_load(text)
        env = Environment.model_validate(raw)
    except yaml.YAMLError as exc:
        raise EnvError(f"not valid YAML: {str(exc)[:200]}") from None
    except ValidationError as exc:
        e = exc.errors()[0]
        raise EnvError(f"{'.'.join(str(p) for p in e['loc']) or 'document'}: {e['msg']}") from None
    unknown = [x for x in env.install.engines if x not in ENGINES] + [t for t in env.install.tasks if t not in TASKS]
    if unknown:
        raise EnvError(f"unknown engine or task: {', '.join(unknown)}")
    if any(g <= 0 or g > 1000 for g in env.gpus_gb):
        raise EnvError("gpus_gb: each GPU must have between 1 and 1000 GB")
    return env
