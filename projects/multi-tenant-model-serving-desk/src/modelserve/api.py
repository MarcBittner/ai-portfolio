from __future__ import annotations

from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import model
from .jobs import JobStore
from .schemas import DescriptorsV1, JobV2, PredictV2
from .tenants import TENANTS, Tenant, UsageMeter

app = FastAPI(title="Model serving desk", version="0.1.0")
usage = UsageMeter()
store = JobStore()


def tenant_of(x_api_key: str | None = Header(default=None)) -> Tenant:
    t = TENANTS.get(x_api_key or "")
    if not t:
        raise HTTPException(401, "missing or unknown X-API-Key")
    return t


def _quota(t: Tenant, rows: int) -> None:
    if usage.remaining(t) < rows:
        raise HTTPException(429, f"row quota exhausted: {max(usage.remaining(t), 0)} rows left, {rows} requested")


@app.exception_handler(HTTPException)
async def _http(_: Request, e: HTTPException):
    return JSONResponse({"error": {"status": e.status_code, "message": e.detail}}, status_code=e.status_code, headers=e.headers)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/tenants")
def tenants():
    return [{"api_key": k, "tenant": t.id, "row_quota": t.row_quota} for k, t in TENANTS.items()]


@app.post("/v1/predict")
def predict_v1(body: DescriptorsV1, response: Response, t: Tenant = Depends(tenant_of)):
    _quota(t, 1)
    usage.charge(t, "1", 1)
    response.headers["Deprecation"] = "true"
    response.headers["Link"] = '</v2/predict>; rel="successor-version"'
    return {"logS": model.predict("1", body.model_dump())["log_s"]}


@app.post("/v2/predict")
def predict_v2(body: PredictV2, t: Tenant = Depends(tenant_of)):
    _quota(t, 1)
    usage.charge(t, "2", 1)
    return {"sample_id": body.sample_id, "model_version": "2", **model.predict("2", body.descriptors.model_dump())}


@app.post("/v2/jobs", status_code=202)
async def submit(body: JobV2, response: Response, t: Tenant = Depends(tenant_of), idempotency_key: str | None = Header(default=None)):
    _quota(t, len(body.rows))
    job, created = store.submit(t.id, [(r.sample_id, r.descriptors.model_dump()) for r in body.rows], idempotency_key)
    if created:
        usage.charge(t, "2", len(body.rows))
    response.headers["Location"] = f"/v2/jobs/{job.id}"
    return {**job.public(with_rows=False), "created": created}


@app.get("/v2/jobs")
def list_jobs(t: Tenant = Depends(tenant_of)):
    return [j.public(with_rows=False) for j in store.list(t.id)]


@app.get("/v2/jobs/{job_id}")
def get_job(job_id: str, t: Tenant = Depends(tenant_of)):
    j = store.get(t.id, job_id)
    if not j:
        raise HTTPException(404, "job not found")
    return j.public()


@app.post("/v2/jobs/{job_id}/retry-failed", status_code=202)
async def retry(job_id: str, t: Tenant = Depends(tenant_of)):
    j = store.get(t.id, job_id)
    if not j:
        raise HTTPException(404, "job not found")
    if j.state == "running":
        raise HTTPException(409, "job is still running")
    n = store.retry_failed(j)
    return {"requeued": n, **j.public(with_rows=False)}


@app.get("/v2/usage")
def get_usage(t: Tenant = Depends(tenant_of)):
    return usage.snapshot(t)


SAMPLE_BATCH = [
    {"sample_id": f"S{i:03d}{suffix}", "descriptors": d}
    for i, (suffix, d) in enumerate(
        [
            ("", {"mol_weight": 180 + 11 * k % 300, "logp": round(-1 + (k % 7) * 0.9, 2), "hbd": k % 5, "hba": 2 + k % 7, "tpsa": 20 + 7 * k % 140})
            for k in range(24)
        ]
        + [
            ("-flaky", {"mol_weight": 310, "logp": 2.1, "hbd": 2, "hba": 5, "tpsa": 70}),
            ("-flaky", {"mol_weight": 255, "logp": 1.4, "hbd": 1, "hba": 4, "tpsa": 55}),
            ("-outage", {"mol_weight": 410, "logp": 3.3, "hbd": 3, "hba": 6, "tpsa": 95}),
            ("-outage", {"mol_weight": 360, "logp": 2.8, "hbd": 2, "hba": 7, "tpsa": 88}),
            ("-poison", {"mol_weight": 1400, "logp": 11.5, "hbd": 0, "hba": 1, "tpsa": 5}),
        ]
    )
]


@app.get("/api/sample-batch")
def sample_batch():
    return {"rows": SAMPLE_BATCH}


_static = Path(__file__).parent / "static"
if _static.is_dir():
    app.mount("/", StaticFiles(directory=_static, html=True), name="static")
