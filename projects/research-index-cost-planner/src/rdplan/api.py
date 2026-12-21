import time
import uuid
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import corpus, planner
from .metrics import Metrics, alerts
from .store import Filters, Store

STATIC = Path(__file__).parent / "static"
CORPUS_SIZE = 6000

store = Store()
metrics = Metrics()
store.ingest(corpus.generate(CORPUS_SIZE))

app = FastAPI(title="research-index-cost-planner")


class Query(BaseModel):
    q: str = Field("", max_length=200)
    kind: str | None = None
    year_from: int | None = Field(None, ge=1900, le=2027)
    org: str | None = None
    limit: int = Field(10, ge=1, le=50)
    strategy: str = Field("auto", pattern="^(auto|relational|search|hybrid)$")

    def filters(self) -> Filters:
        return Filters(self.kind or None, self.year_from, self.org or None)


class Batch(BaseModel):
    records: list = Field(max_length=2000)


class Fault(BaseModel):
    search_index: str = Field(pattern="^(up|down)$")


@app.middleware("http")
async def observe(request: Request, call_next):
    rid = uuid.uuid4().hex[:8]
    t0 = time.perf_counter()
    ok = True
    try:
        response = await call_next(request)
        ok = response.status_code < 500
    except Exception as e:
        ok = False
        response = JSONResponse({"error": "internal_error", "type": type(e).__name__, "request_id": rid}, status_code=500)
    path = request.scope.get("route").path if request.scope.get("route") else request.url.path
    if path.startswith("/api/") and path != "/api/metrics":
        metrics.record(path, (time.perf_counter() - t0) * 1000, ok)
    response.headers["x-request-id"] = rid
    return response


@app.get("/health")
def health():
    return {"ok": True, "docs": len(store), "search_index": "up" if store.search_up else "down"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/stats")
def stats():
    return store.stats()


@app.post("/api/search")
def search(body: Query):
    out = planner.plan_and_run(store, body.q, body.filters(), body.limit, body.strategy)
    if out["degraded"]:
        metrics.fallback()
    return out


@app.post("/api/compare")
def compare(body: Query):
    return planner.compare(store, body.q, body.filters(), body.limit)


@app.get("/api/sample-batch")
def sample_batch():
    good = [{"id": f"X-new-{i}", "kind": "paper", "year": 2026, "org": "Northwind Labs", "field": "genomics",
             "title": f"Sequencing assembly note {i}", "abstract": "A new assembly method for long-read sequencing.", "cites": 0}
            for i in range(3)]
    bad = [
        {"id": "X-bad-year", "kind": "paper", "year": 3026, "org": "Solace Labs", "title": "Future paper", "abstract": "Typo in year."},
        {"id": "X-bad-kind", "kind": "preprint", "year": 2025, "org": "Solace Labs", "title": "Unknown kind", "abstract": "Not paper or patent."},
        {"id": "", "kind": "patent", "year": 2024, "org": "Solace Labs", "title": "No id", "abstract": "Missing identifier.", "cites": -2},
    ]
    return {"records": good + bad}


@app.post("/api/ingest")
def ingest(body: Batch):
    return store.ingest(body.records)


@app.get("/api/quarantine")
def quarantine():
    return {"rows": store.quarantine()}


@app.post("/api/faults")
def faults(body: Fault):
    store.search_up = body.search_index == "up"
    return {"search_index": body.search_index}


@app.get("/api/metrics")
def get_metrics():
    snap = metrics.snapshot()
    accepted = len(store)
    return {**snap, "alerts": alerts(snap, store.quarantine_count(), accepted, store.search_up)}
