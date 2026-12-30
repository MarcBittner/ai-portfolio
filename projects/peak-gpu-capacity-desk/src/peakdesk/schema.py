import csv
import io

from pydantic import BaseModel, Field, ValidationError

COLUMNS = ["name", "owner", "peak_rps", "service_ms", "slots", "gpus_per_replica", "p99_target_ms", "priority",
           "fallback_ms"]


class Service(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    owner: str = Field(min_length=1, max_length=30)
    peak_rps: float = Field(gt=0, le=200_000)
    service_ms: float = Field(ge=1, le=20_000)
    slots: int = Field(ge=1, le=32)
    gpus_per_replica: int = Field(ge=1, le=16)
    p99_target_ms: float = Field(ge=1, le=120_000)
    priority: int = Field(ge=1, le=9)
    fallback_ms: float = Field(ge=0, le=20_000)


class Pool(BaseModel):
    gpu: str
    cloud: str
    count: int = Field(ge=0, le=2000)
    hourly_usd: float
    speed: float


class Job(BaseModel):
    name: str
    gpu: str
    gpus: int = Field(ge=0, le=2000)
    can_pause: bool


class PlanRequest(BaseModel):
    multiplier: float = Field(default=1.3, ge=0.5, le=3.0)
    pause_jobs: bool = True
    use_fallback: bool = True
    counts: dict[str, int] | None = None
    services_csv: str | None = Field(default=None, max_length=4000)


def parse_services(text: str) -> list[Service]:
    rows = [r for r in csv.reader(io.StringIO(text.strip())) if any(c.strip() for c in r)]
    if not rows or [c.strip() for c in rows[0]] != COLUMNS:
        raise ValueError("Line 1 must be the header: " + ",".join(COLUMNS))
    if not 2 <= len(rows) <= 13:
        raise ValueError("Give 1 to 12 services under the header.")
    out: list[Service] = []
    for number, row in enumerate(rows[1:], start=2):
        if len(row) != len(COLUMNS):
            raise ValueError(f"Line {number}: {len(COLUMNS)} values are needed, {len(row)} given.")
        try:
            out.append(Service(**{k: v.strip() for k, v in zip(COLUMNS, row, strict=True)}))
        except ValidationError as error:
            first = error.errors()[0]
            raise ValueError(f"Line {number}, {first['loc'][0]}: {first['msg']}") from None
    if len({s.name for s in out}) != len(out):
        raise ValueError("Each service needs its own name.")
    return out
