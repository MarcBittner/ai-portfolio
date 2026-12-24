"""The only thing a model may write: a small typed query over allow-listed fields. No code is ever run from it."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

NUMBERS = ("link_gbps", "free_gbps", "transfer_hours", "cloud_latency_ms")
FLAGS = ("has_single_point", "encrypted")
SEGMENTS = ("enterprise", "government", "community")
FieldName = Literal["segment", "link_gbps", "free_gbps", "transfer_hours", "cloud_latency_ms",
                    "has_single_point", "encrypted"]


class Filter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: FieldName
    op: Literal["eq", "gt", "gte", "lt", "lte"]
    value: bool | float | str

    @model_validator(mode="after")
    def typed(self):
        if self.field == "segment":
            ok = self.op == "eq" and self.value in SEGMENTS
        elif self.field in FLAGS:
            ok = self.op == "eq" and isinstance(self.value, bool)
        else:
            ok = isinstance(self.value, float | int) and not isinstance(self.value, bool)
            ok = ok and 0 <= self.value <= 100_000
        if not ok:
            raise ValueError(f"{self.field} {self.op} {self.value!r} is not a valid filter")
        return self


class Spec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=3, max_length=90)
    filters: list[Filter] = Field(min_length=1, max_length=4)
    sort_by: Literal["id", "link_gbps", "free_gbps", "transfer_hours", "cloud_latency_ms"] = "id"
    descending: bool = False
    volume_tb: float = Field(default=20, gt=0, le=1000)
