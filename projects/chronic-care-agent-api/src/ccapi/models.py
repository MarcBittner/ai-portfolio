from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator

LOINC = {
    "4548-4": ("hba1c", "%", 3.0, 20.0),
    "2339-0": ("glucose", "mg/dL", 20.0, 700.0),
    "8480-6": ("systolic_bp", "mmHg", 50.0, 260.0),
}


class Patient(BaseModel):
    id: str
    name: str
    birth_year: int = Field(ge=1900, le=2026)
    condition: str


class Reading(BaseModel):
    patient_id: str
    kind: Literal["hba1c", "glucose", "systolic_bp"]
    value: float
    unit: str
    taken: date


class Quarantined(BaseModel):
    resource_id: str
    reasons: list[str]


class Flag(BaseModel):
    code: str
    severity: Literal["routine", "urgent"]
    detail: str


class Draft(BaseModel):
    text: str
    source: Literal["model", "template"]
    label: str | None = None
    problems: list[str] = []


class Review(BaseModel):
    id: int
    patient_id: str
    flags: list[Flag]
    draft: Draft
    urgent: bool
    status: Literal["pending", "approved", "rejected", "edited"] = "pending"
    reviewer: str | None = None
    final_text: str | None = None


class Decision(BaseModel):
    action: Literal["approve", "reject", "edit"]
    reviewer: str = Field(min_length=2, max_length=60)
    text: str | None = Field(default=None, max_length=600)

    @field_validator("text")
    @classmethod
    def edit_needs_text(cls, v: str | None) -> str | None:
        return v.strip() if v else v
