from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class DescriptorsV1(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mol_weight: float = Field(ge=50, le=1500)
    logp: float = Field(ge=-6, le=12)
    hbd: int = Field(ge=0, le=20)
    hba: int = Field(ge=0, le=30)
    tpsa: float = Field(ge=0, le=400)


class Descriptors(DescriptorsV1):
    pass


class PredictV2(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sample_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9._-]+$")
    descriptors: Descriptors


class JobV2(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rows: list[PredictV2] = Field(min_length=1, max_length=200)
