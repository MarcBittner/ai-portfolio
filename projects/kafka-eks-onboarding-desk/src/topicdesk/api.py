from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import files, review
from .platform import CLUSTER, NODES, PRICES, SAMPLES

app = FastAPI(title="Kafka and EKS request desk")
STATIC = Path(__file__).parent / "static"


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    team: str = Field(max_length=60)
    topic: str = Field(max_length=120)
    peak_mb_s: float = Field(gt=0, le=500)
    avg_mb_s: float = Field(ge=0.01, le=500)
    message_kb: float = Field(ge=0.1, le=1024)
    consumer_groups: int = Field(ge=1, le=20)
    consumer_mb_s_per_partition: float = Field(ge=0.5, le=100)
    partitions: int = Field(ge=1, le=1000)
    replication_factor: int = Field(ge=1, le=5)
    min_insync_replicas: int = Field(ge=1, le=5)
    acks: Literal["all", "1", "0"]
    retention_hours: int = Field(ge=1, le=2160)
    schema_check: Literal["backward", "full", "none"]
    pods: int = Field(ge=1, le=200)
    max_pods: int = Field(ge=1, le=200)
    cpu_per_pod: float = Field(ge=0.05, le=8)
    mem_gib_per_pod: float = Field(ge=0.05, le=30)
    iam: Literal["this-topic", "all-kafka"]
    availability_slo: float = Field(ge=90, le=99.99)


@app.exception_handler(RequestValidationError)
def bad_input(_: Request, e: RequestValidationError):
    bad = "; ".join(f"{'.'.join(map(str, x['loc'][1:])) or 'request'}: {x['msg']}" for x in e.errors()[:4])
    return JSONResponse({"detail": f"Not accepted. {bad}"}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/samples")
def samples():
    return {"samples": SAMPLES, "cluster": CLUSTER, "nodes": NODES, "prices": PRICES}


@app.post("/api/review")
def run(ask: Ask):
    q = ask.model_dump()
    cap = review.capacity(q)
    found = review.checks(q, cap)
    numbers = review.slo(q)
    named = next(c["ok"] for c in found if c["id"] == "names")
    return {
        "checks": found,
        "ready": all(c["ok"] for c in found),
        "capacity": cap,
        "cost": review.cost(q),
        "slo": numbers,
        "fixed": review.fixed(q),
        "files": files.build(q, numbers) if named else {},
    }


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
