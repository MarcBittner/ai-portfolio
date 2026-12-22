from typing import Literal

from pydantic import BaseModel, Field

Cloud = Literal["aws", "azure", "gcp", "oci"]
Workload = Literal["file_services", "backup_archive", "analytics", "ai_ml"]
Protocol = Literal["NFS", "SMB", "S3"]


class Discovery(BaseModel):
    """What discovery learned. None means not yet asked."""

    customer: str
    industry: str
    workload: Workload
    cloud: Cloud
    protocols: list[Protocol] = Field(default_factory=list)
    capacity_tb: float | None = Field(None, gt=0, le=1_000_000)
    growth_pct: float | None = Field(None, ge=0, le=300)
    hot_pct: float | None = Field(None, ge=0, le=100)
    read_gbps: float | None = Field(None, ge=0, le=1000)
    daily_change_tb: float | None = Field(None, ge=0, le=10_000)
    sites: int | None = Field(None, ge=1, le=500)
    link_gbps: float | None = Field(None, gt=0, le=1000)
    rpo_hours: float | None = Field(None, gt=0, le=720)
    rto_hours: float | None = Field(None, gt=0, le=720)
    restore_tb: float | None = Field(None, gt=0, le=1_000_000)
    retention_years: float | None = Field(None, ge=0, le=100)
    budget_owner: str = ""
    decision_date: str = ""
