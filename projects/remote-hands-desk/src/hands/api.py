from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field

from hands import engine, world

app = FastAPI(title="Remote hands work order desk", docs_url=None, redoc_url=None)


class Job(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str = Field(max_length=10)
    start: str = Field(max_length=5)
    asset: str | None = Field(None, max_length=20)
    part: str | None = Field(None, max_length=5)
    model: str | None = Field(None, max_length=10)
    rack: str | None = Field(None, max_length=10)
    u: int | None = Field(None, ge=1, le=42)


class Report(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rack: str = Field("", max_length=10)
    u: int | None = Field(None, ge=1, le=42)
    serial_out: str = Field("", max_length=20)
    serial_in: str = Field("", max_length=20)
    light: str = Field("", max_length=10)
    photos: int = Field(0, ge=0, le=50)


class Close(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job: Job
    report: Report


def guard(fn, *args):
    try:
        return fn(*args)
    except engine.BadJob as e:
        raise HTTPException(422, str(e)) from None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/world")
def estate():
    return {
        "sites": world.SITES,
        "servers": world.SERVERS,
        "spares": world.SPARES,
        "models": world.NEW_SERVERS,
        "racks": {
            r: {**v, "amps_now": round(engine.rack_amps(r), 1), "limit": round(v["amps"] * engine.MAX_LOAD, 1)} for r, v in world.RACKS.items()
        },
    }


@app.post("/api/plan")
def plan(job: Job):
    return guard(engine.plan, job.model_dump())


@app.post("/api/close")
def close(body: Close):
    return guard(engine.verify, body.job.model_dump(), body.report.model_dump())


@app.get("/api/providers")
def providers(sla: int = 30):
    if not 1 <= sla <= 240:
        raise HTTPException(422, "sla: from 1 to 240 minutes")
    return {"providers": engine.providers(sla)}
