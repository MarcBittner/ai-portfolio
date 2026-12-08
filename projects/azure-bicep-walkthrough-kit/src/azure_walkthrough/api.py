from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import bicep, explain, llm, ops, review, samples, training, walkthrough
from .evaluate import run as run_eval

app = FastAPI(title="azure-bicep-walkthrough-kit", version="0.1.0")
STATIC = Path(__file__).parent / "static"
_eval_cache: dict[str, Any] = {}


class Src(BaseModel):
    bicep: str = Field(max_length=40_000)


class ExplainReq(Src):
    item: str = Field(max_length=120)
    audience: str = "admin"
    use_llm: bool = False
    metrics: str = "disk-bound"


class TsReq(Src):
    scenario: str = "ssh"
    source_ip: str = Field(default="203.0.113.7", max_length=45)
    port: int = Field(default=22, ge=1, le=65535)


class MetricsReq(Src):
    metric_set: str = "disk-bound"


class GradeReq(Src):
    record: str = Field(max_length=120)
    answer: str = Field(max_length=6000)


def _tpl(src: Src) -> bicep.Template:
    try:
        tpl = bicep.parse(src.bicep)
    except bicep.BicepError as e:
        raise HTTPException(400, f"Bicep error: {e}") from None
    if not tpl.resources:
        raise HTTPException(400, "no resources found in the template")
    return tpl


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/samples")
def list_samples() -> dict[str, Any]:
    return {"samples": [{"name": k, "label": v["label"], "bicep": samples.sample_text(k)} for k, v in samples.SAMPLES.items()],
            "metric_sets": {k: v["label"] for k, v in ops.METRIC_SETS.items()}}


@app.post("/api/analyze")
def analyze(req: Src) -> dict[str, Any]:
    tpl = _tpl(req)
    f = review.review(tpl)
    iam = [{**a, "summary": review.ROLES[a["role"]]["summary"] if a["role"] else "unknown role"} for a in review.assignments(tpl)]
    return {"summary": review.summary(tpl, f), "findings": f, "walkthrough": walkthrough.build(tpl), "iam": iam}


@app.post("/api/troubleshoot")
def troubleshoot(req: TsReq) -> dict[str, Any]:
    tpl = _tpl(req)
    if req.scenario == "ssh":
        return ops.diagnose_ssh(tpl, req.source_ip, req.port)
    if req.scenario == "blob403":
        return ops.diagnose_blob_403(tpl)
    raise HTTPException(404, "unknown scenario")


@app.post("/api/metrics")
def metrics(req: MetricsReq) -> dict[str, Any]:
    if req.metric_set not in ops.METRIC_SETS:
        raise HTTPException(404, "unknown metric set")
    return {"readings": ops.read_metrics(_tpl(req), req.metric_set)}


@app.post("/api/explain")
def explain_ep(req: ExplainReq, request: Request) -> dict[str, Any]:
    tpl = _tpl(req)
    item: dict[str, Any] | None = None
    if req.item.startswith("ts:"):
        item = ops.diagnose_ssh(tpl) if req.item == "ts:ssh" else ops.diagnose_blob_403(tpl)
    elif req.item.startswith("metric:"):
        item = next((m for m in ops.read_metrics(tpl, req.metrics) if m["metric"] == req.item[7:]), None)
        if item:
            item = {**item, "title": item["metric"]}
    else:
        item = next((f for f in review.review(tpl) if f["id"] == req.item), None)
    if item is None:
        raise HTTPException(404, "unknown item")
    return explain.explain(item, req.audience, req.use_llm, _visitor(request))


@app.post("/api/records")
def records(req: Src) -> PlainTextResponse:
    return PlainTextResponse(training.jsonl(training.records(_tpl(req), "bicep-walkthrough-kit")),
                             media_type="application/x-ndjson")


@app.post("/api/record-list")
def record_list(req: Src) -> dict[str, Any]:
    return {"records": training.records(_tpl(req), "bicep-walkthrough-kit")}


@app.post("/api/grade")
def grade(req: GradeReq) -> dict[str, Any]:
    rec = next((r for r in training.records(_tpl(req), "") if r["id"] == req.record), None)
    if rec is None:
        raise HTTPException(404, "unknown record")
    return training.grade(rec, req.answer)


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    if "r" not in _eval_cache:
        _eval_cache["r"] = run_eval()
    return _eval_cache["r"]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
