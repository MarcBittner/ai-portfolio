from pydantic import BaseModel, Field

COLUMNS = ["claim_id", "member_id", "provider_id", "service_date", "amount", "status"]
STATUSES = ["paid", "denied", "pending"]


class Contract(BaseModel):
    require_ids: bool = True
    unique_claim: bool = True
    known_status: bool = True
    date_window: bool = True
    file_date: str = Field("2026-03-31", pattern=r"^\d{4}-\d{2}-\d{2}$")
    max_age_days: int = Field(365, ge=1, le=3650)
    max_amount: float = Field(50000, gt=0, le=1e9)
    max_quarantine_pct: float = Field(5, ge=0, le=100)
    expected_rows: int | None = Field(None, ge=0, le=10**9)
    expected_total: float | None = Field(None, ge=-1e12, le=1e12)
