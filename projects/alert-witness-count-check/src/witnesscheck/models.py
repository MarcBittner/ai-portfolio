from typing import Literal

from pydantic import BaseModel, Field, field_validator

AGENTS = ("signins", "programs", "connections")
Agent = Literal["signins", "programs", "connections"]
Says = Literal["harmless", "break-in", "cannot-tell"]


class Finding(BaseModel):
    """What one agent hands on. `given` names the findings it was handed, so code can follow them to lines."""

    agent: Agent
    says: Says
    claim: str = Field(max_length=600)
    subject: str = Field(default="", max_length=300)
    fields: dict[str, str] = Field(default_factory=dict)
    cites: list[str] = Field(default_factory=list)
    given: list[Agent] = Field(default_factory=list)

    @field_validator("fields", mode="before")
    @classmethod
    def as_text(cls, value):
        # Log values are compared as text, so a byte count may arrive as a number.
        if isinstance(value, dict):
            return {k: str(v) for k, v in value.items()}
        return value


class Result(BaseModel):
    verdict: Literal["break-in", "harmless", "person"]
    missing: str = ""
    witness_line: str = ""
    witnesses: list[str] = Field(default_factory=list)
    traces: dict[str, list[str]] = Field(default_factory=dict)
    refused: dict[str, list[str]] = Field(default_factory=dict)
