from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from schoolhours import slo

app = FastAPI(title="School-hours error budget", docs_url=None, redoc_url=None)
Region = Literal["sydney", "colombo", "london", "newyork", "losangeles"]


class Incident(BaseModel):
    model_config = ConfigDict(extra="forbid")
    day: Literal["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    start_utc: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    duration: int = Field(ge=1, le=1440)
    failed_percent: float = Field(gt=0, le=100)
    fail_open: bool = False
    regions: list[Region] = Field(min_length=1, max_length=5)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html", headers={"Cache-Control": "no-cache"})


@app.post("/api/replay")
def replay(i: Incident):
    return {**slo.replay(**i.model_dump()), "terraform": slo.terraform(i.regions)}
