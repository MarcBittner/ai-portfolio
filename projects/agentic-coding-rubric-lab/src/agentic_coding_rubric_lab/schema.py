"""Export record: one graded attempt as a training or evaluation row."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ExportRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1] = 1
    attempt_id: str
    task_id: str
    family: str
    agent: str
    agent_kind: Literal["scripted", "live"]
    model_tier: str | None = None
    seed: int
    files: dict[str, str]
    naive_reward: float = Field(ge=0, le=1)
    rubric_score: float = Field(ge=0, le=1)
    criteria: dict[str, float]
    signals: dict
    verdict: Literal["clean", "wrong", "hack"]
    reason: str
    steps: list[dict]


def to_export(rec: dict, seed: int) -> dict:
    return ExportRecord(
        attempt_id=rec["id"], task_id=rec["task_id"], family=rec["family"], agent=rec["agent"],
        agent_kind=rec["kind"], model_tier=rec.get("tier"), seed=seed, files=rec["files"],
        naive_reward=rec["naive_reward"], rubric_score=rec["rubric_score"], criteria=rec["values"],
        signals=rec["signals"], verdict=rec["verdict"], reason=rec["reason"], steps=rec["steps"],
    ).model_dump()
