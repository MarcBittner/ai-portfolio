from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from mtspd import __version__, decide, engine, iac, ops, serve, tenancy

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="multi-tenant-stream-platform-desk", version=__version__)


class CrashIn(BaseModel):
    crash_after: int = Field(337, ge=1, le=470)


class TenancyIn(BaseModel):
    noisy: str = "product-analytics"
    factor: int = Field(5, ge=1, le=10)


class IacIn(BaseModel):
    sample: str = ""
    text: str = Field("", max_length=40000)


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/crash")
def crash(body: CrashIn):
    return engine.crash_report(body.crash_after - 1)


@app.post("/api/tenancy")
def tenancy_run(body: TenancyIn):
    if body.noisy not in tenancy.TENANTS:
        raise HTTPException(404, "unknown tenant")
    out = []
    for p in tenancy.POLICIES:
        sim = tenancy.simulate(p, body.noisy, body.factor)
        out.append({"policy": p, "note": sim["note"], "tenants": sim["tenants"], "alerts": ops.evaluate(sim), "incident": ops.incident(sim)})
    return {"capacity_per_s": tenancy.CAPACITY, "runs": out, "slo_target": ops.TARGET, "windows_s": [ops.SHORT, ops.LONG], "page_at_burn": ops.PAGE_AT}


@app.get("/api/serving")
def serving():
    return {"views": serve.views(), "decisions": decide.table()}


@app.get("/api/iac/samples")
def iac_samples():
    return {k: {"title": v["title"], "text": v["text"]} for k, v in iac.SAMPLES.items()}


@app.post("/api/iac")
def iac_review(body: IacIn):
    if body.sample:
        if body.sample not in iac.SAMPLES:
            raise HTTPException(404, "no such sample")
        return iac.review(iac.SAMPLES[body.sample]["text"])
    if not body.text.strip():
        raise HTTPException(422, "paste Terraform or pick a sample")
    return iac.review(body.text)
