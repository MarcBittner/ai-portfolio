from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from plandesk import model

app = FastAPI(title="Serving plan desk", docs_url=None, redoc_url=None, openapi_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"


class Scenario(BaseModel):
    model: Literal["dense-70", "moe-230", "moe-670"]
    gpu: Literal["g48", "g80", "g141", "g192"]
    gpus_per_node: int = Field(ge=1, le=16)
    nodes: int = Field(ge=1, le=32)
    lowest_precision: Literal["fp16", "fp8", "int4"]
    prompt_tokens: int = Field(ge=1, le=200_000)
    output_tokens: int = Field(ge=1, le=32_000)
    concurrency: int = Field(ge=1, le=100_000)
    ttft_ms: int = Field(ge=10, le=600_000)
    tpot_ms: int = Field(ge=1, le=10_000)
    gpu_link_gb: float = Field(gt=0, le=4000)
    node_link_gbit: float = Field(gt=0, le=3200)
    shared_prefix: bool = False


class PlanRequest(Scenario):
    factor: float = Field(default=1.0, ge=0.2, le=10)


class CheckRequest(Scenario):
    plan_id: str = Field(max_length=30)
    bench: str = Field(max_length=4000)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > 10_000:
        return JSONResponse({"detail": "request too large"}, status_code=413)
    return await call_next(request)


@app.get("/")
def page():
    return FileResponse(PAGE, headers={"Cache-Control": "no-cache"})


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/options")
def options():
    return {"models": {k: v["label"] for k, v in model.MODELS.items()},
            "gpus": model.GPUS, "defaults": model.DEFAULTS, "bench": model.sample_bench()}


@app.post("/api/plan")
def plan(req: PlanRequest):
    body = req.model_dump()
    return model.plan(body, body.pop("factor"))


@app.post("/api/check")
def check(req: CheckRequest):
    body = req.model_dump()
    plan_id, bench = body.pop("plan_id"), body.pop("bench")
    try:
        return model.check(body, plan_id, bench)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
