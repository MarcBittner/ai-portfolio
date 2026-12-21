import json
import os
import time
import uuid
from collections import deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .db import Store
from .review import explain, scan, verdict

BUCKETS = (0.005, 0.025, 0.1, 0.5, 2.0)


class Metrics:
    def __init__(self) -> None:
        self.requests: dict[tuple[str, str, int], int] = {}
        self.hist = [0] * (len(BUCKETS) + 1)
        self.total_seconds = 0.0
        self.recent: deque[dict] = deque(maxlen=25)

    def observe(self, method: str, route: str, status: int, seconds: float, rid: str) -> None:
        key = (method, route, status)
        self.requests[key] = self.requests.get(key, 0) + 1
        self.total_seconds += seconds
        for i, b in enumerate(BUCKETS):
            if seconds <= b:
                self.hist[i] += 1
                break
        else:
            self.hist[-1] += 1
        self.recent.appendleft({"id": rid, "method": method, "route": route, "status": status, "ms": round(seconds * 1000, 1)})

    def prometheus(self) -> str:
        lines = ["# TYPE http_requests_total counter"]
        for (m, r, s), n in sorted(self.requests.items()):
            lines.append(f'http_requests_total{{method="{m}",route="{r}",status="{s}"}} {n}')
        lines.append("# TYPE http_request_duration_seconds histogram")
        cum = 0
        for b, c in zip(BUCKETS, self.hist):
            cum += c
            lines.append(f'http_request_duration_seconds_bucket{{le="{b}"}} {cum}')
        cum += self.hist[-1]
        lines.append(f'http_request_duration_seconds_bucket{{le="+Inf"}} {cum}')
        lines.append(f"http_request_duration_seconds_sum {self.total_seconds:.6f}")
        lines.append(f"http_request_duration_seconds_count {cum}")
        return "\n".join(lines) + "\n"

    def snapshot(self) -> dict:
        total = sum(self.requests.values())
        errors = sum(n for (_, _, s), n in self.requests.items() if s >= 500)
        client = sum(n for (_, _, s), n in self.requests.items() if 400 <= s < 500)
        return {
            "requests": total,
            "server_errors": errors,
            "client_errors": client,
            "mean_ms": round(self.total_seconds / total * 1000, 2) if total else 0,
            "recent": list(self.recent),
        }


class SampleIn(BaseModel):
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    depth_cm: int
    organic_carbon_pct: float = Field(ge=0, le=20)
    ph: float = Field(ge=3, le=11)
    bulk_density: float = Field(ge=0.5, le=2.2)


class ReviewIn(BaseModel):
    diff: str = Field(min_length=1, max_length=20000)


app = FastAPI(title="soil-survey-data-ops")
store = Store()
metrics = Metrics()


@app.middleware("http")
async def observe(request: Request, call_next):
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["x-request-id"] = rid
        return response
    finally:
        route = request.scope.get("route")
        path = getattr(route, "path", None) or ("/static" if request.url.path.startswith("/assets") else request.url.path)
        metrics.observe(request.method, path, status, time.perf_counter() - start, rid)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/ready")
def ready() -> dict:
    store.fields()
    return {"status": "ready", "database": "ok"}


@app.get("/metrics", response_class=PlainTextResponse)
def prom() -> str:
    return metrics.prometheus()


@app.get("/api/ops")
def ops() -> dict:
    path = Path(os.environ.get("PIPELINE_FILE", Path(__file__).resolve().parents[2] / "pipeline.json"))
    pipeline = json.loads(path.read_text())["stages"] if path.exists() else []
    return {"build": os.environ.get("GIT_SHA", "dev"), "pipeline": pipeline, **metrics.snapshot()}


@app.get("/api/fields")
def fields() -> list[dict]:
    return store.fields()


def _need_field(field_id: int) -> None:
    if not store.field_exists(field_id):
        raise HTTPException(404, "unknown field")


@app.get("/api/fields/{field_id}/samples")
def samples(field_id: int) -> list[dict]:
    _need_field(field_id)
    return store.samples(field_id)


@app.get("/api/fields/{field_id}/summary")
def summary(field_id: int) -> dict:
    _need_field(field_id)
    return store.summary(field_id)


@app.post("/api/fields/{field_id}/samples", status_code=201)
def add_sample(field_id: int, body: SampleIn) -> dict:
    _need_field(field_id)
    if body.depth_cm not in (15, 30, 60, 100):
        raise HTTPException(422, "depth_cm must be one of 15, 30, 60, 100")
    return store.add_sample(field_id, body.model_dump())


@app.post("/api/review")
def review(body: ReviewIn, request: Request) -> dict:
    findings = scan(body.diff)
    return {
        "verdict": verdict(findings),
        "findings": [f.__dict__ for f in findings],
        "explanation": explain(findings, request.headers.get("x-visitor-id", "")),
    }


_static = os.environ.get("STATIC_DIR")
if _static and Path(_static).is_dir():
    app.mount("/assets", StaticFiles(directory=Path(_static) / "assets"), name="assets")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(Path(_static) / "index.html")
