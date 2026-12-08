from __future__ import annotations

import hashlib
import json
from typing import Any

from pydantic import BaseModel, Field, field_validator

from .data import CEILING_DOLLARS, COUNTERPARTIES, REGIONS


class Policy(BaseModel):
    version: int = 1
    max_per_tx: float = Field(gt=0, le=CEILING_DOLLARS)
    daily_cap: float = Field(gt=0, le=CEILING_DOLLARS)
    approval_over: float | None = Field(default=None, gt=0, le=CEILING_DOLLARS)
    allowed_counterparties: list[str] = []
    blocked_regions: list[str] = []
    blocked_categories: list[str] = []

    @field_validator("allowed_counterparties")
    @classmethod
    def _cp(cls, v: list[str]) -> list[str]:
        bad = [x for x in v if x not in COUNTERPARTIES]
        if bad:
            raise ValueError(f"unknown counterparties: {bad}")
        return sorted(set(v))

    @field_validator("blocked_regions")
    @classmethod
    def _rg(cls, v: list[str]) -> list[str]:
        bad = [x for x in v if x not in REGIONS]
        if bad:
            raise ValueError(f"unknown regions: {bad}")
        return sorted(set(v))

    @field_validator("blocked_categories")
    @classmethod
    def _cat(cls, v: list[str]) -> list[str]:
        return sorted(set(v))

    def digest(self) -> str:
        return hashlib.sha256(json.dumps(self.model_dump(), sort_keys=True).encode()).hexdigest()[:12]


def seed_policy() -> Policy:
    return Policy(
        version=1, max_per_tx=5000, daily_cap=8000, approval_over=2500,
        allowed_counterparties=["northwind-freight", "cobalt-cloud", "lumen-legal", "harbor-supplies"],
        blocked_regions=["ZN"], blocked_categories=["gambling"],
    )


def lint(p: Policy) -> list[dict[str, str]]:
    out = []
    if p.approval_over is not None and p.approval_over >= p.max_per_tx:
        out.append({"level": "warn", "text": "The approval threshold is not below the per-payment limit, so no payment can ever be held for approval."})
    if p.daily_cap < p.max_per_tx:
        out.append({"level": "warn", "text": "The daily cap is below the per-payment limit: one allowed payment can exceed the cap."})
    if not p.allowed_counterparties:
        out.append({"level": "error", "text": "The allowlist is empty, so every counterparty is denied."})
    if p.approval_over is None:
        out.append({"level": "warn", "text": "No approval threshold: no payment waits for a human."})
    return out


def diff(old: Policy, new: Policy) -> list[dict[str, Any]]:
    a, b = old.model_dump(), new.model_dump()
    return [{"field": k, "from": a[k], "to": b[k]} for k in a if k != "version" and a[k] != b[k]]
