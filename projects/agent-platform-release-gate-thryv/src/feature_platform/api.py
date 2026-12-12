from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import llm
from .data import CASES, SAMPLES, TENANTS
from .workflow import run_pipeline, triage
from .engine import ACCURACY_FLOOR, FEATURE, MAX_CLASS_DROP, MAX_TOKEN_GROWTH, PRICE_IN, PRICE_OUT, Platform, parse_label

app = FastAPI(title="AI platform release desk")
STATIC = Path(__file__).parent / "static"
platform = Platform()
LIVE_CHECK_N = 6


class NewVersion(BaseModel):
    text: str = Field(min_length=20, max_length=4000)
    note: str = Field(default="", max_length=200)


class Classify(BaseModel):
    tenant: str
    text: str = Field(min_length=1, max_length=500)
    live: bool = False


class Pin(BaseModel):
    version: str | None = None


class Sim(BaseModel):
    days: int = Field(default=7, ge=1, le=14)


def _visitor(request: Request) -> str:
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return ip.split(",")[0].strip()


def _version(v: str) -> dict:
    if v not in platform.versions:
        raise HTTPException(404, "unknown version")
    return platform.versions[v]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "gateway": bool(llm.gateway_url())}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state() -> dict:
    return {
        "feature": FEATURE, "production": platform.production,
        "versions": [{**v, "report": platform.reports.get(k)} for k, v in platform.versions.items()],
        "tenants": [{"tenant": t, "budget": c["budget"], "pin": platform.pins.get(t),
                     "effective": platform.effective_version(t), "spent": platform.spend(t),
                     "budget_state": platform.budget_state(t)} for t, c in TENANTS.items()],
        "samples": SAMPLES, "gate": {"accuracy_floor": ACCURACY_FLOOR, "max_class_drop": MAX_CLASS_DROP,
                                      "max_token_growth": MAX_TOKEN_GROWTH, "labelled_cases": len(CASES)},
        "history": platform.history, "price": {"in_per_m": PRICE_IN, "out_per_m": PRICE_OUT}, "gateway": bool(llm.gateway_url()),
    }


@app.post("/api/versions")
def new_version(b: NewVersion) -> dict:
    return platform.new_version(b.text, b.note)


@app.post("/api/versions/{v}/gate")
def run_gate(v: str) -> dict:
    _version(v)
    return platform.evaluate(v)


@app.post("/api/versions/{v}/promote")
def promote(v: str) -> dict:
    _version(v)
    try:
        return platform.promote(v)
    except PermissionError as e:
        raise HTTPException(403, str(e)) from e
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.post("/api/versions/{v}/canary/{tenant}")
def canary(v: str, tenant: str) -> dict:
    _version(v)
    if tenant not in TENANTS:
        raise HTTPException(404, "unknown tenant")
    try:
        return platform.canary(v, tenant)
    except PermissionError as e:
        raise HTTPException(403, str(e)) from e


@app.post("/api/rollback")
def rollback() -> dict:
    try:
        return platform.rollback()
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.get("/api/pipeline")
def pipeline() -> dict:
    p = run_pipeline()
    return {**p, "clean": [{k: v for k, v in r.items() if k != "gold"} for r in p["clean"]]}


@app.post("/api/workflow/run")
def workflow_run() -> dict:
    return triage(platform, platform.label_for_version)


@app.post("/api/versions/{v}/live-check")
def live_check(v: str, request: Request) -> dict:
    prompt = _version(v)["text"]
    visitor = _visitor(request)
    cases = CASES[:: len(CASES) // LIVE_CHECK_N][:LIVE_CHECK_N]

    def one(case: tuple[str, str]) -> dict:
        res = llm.label_comment(prompt, case[0], visitor)
        got = parse_label(res["text"], prompt) if res.get("text") else None
        return {"comment": case[0], "gold": case[1], "predicted": got, "tier": res.get("tier"), "label": res["label"]}

    with ThreadPoolExecutor(3) as ex:
        rows = list(ex.map(one, cases))
    answered = [r for r in rows if r["predicted"]]
    return {"version": v, "n": len(rows), "answered": len(answered), "correct": sum(r["predicted"] == r["gold"] for r in answered),
            "rows": rows, "note": "spot check on a small model; the gate decision above always uses the full offline run"}


@app.post("/api/classify")
def classify(b: Classify, request: Request) -> dict:
    if b.tenant not in TENANTS:
        raise HTTPException(404, "unknown tenant")
    visitor = _visitor(request)
    fn = (lambda p, c: llm.label_comment(p, c, visitor)) if b.live else None
    try:
        return platform.classify(b.tenant, b.text, fn)
    except PermissionError as e:
        raise HTTPException(429, str(e)) from e


@app.post("/api/tenants/{t}/pin")
def pin(t: str, b: Pin) -> dict:
    if t not in TENANTS:
        raise HTTPException(404, "unknown tenant")
    if b.version is None:
        platform.pins.pop(t, None)
    else:
        _version(b.version)
        platform.pins[t] = b.version
    return {"tenant": t, "effective": platform.effective_version(t)}


@app.post("/api/simulate")
def simulate(b: Sim) -> dict:
    return platform.simulate(b.days)


@app.get("/api/usage")
def usage() -> dict:
    return platform.usage()


@app.get("/api/tenant/usage")
def tenant_usage(tenant: str, x_tenant_key: str = Header(default="")) -> dict:
    if tenant not in TENANTS or TENANTS[tenant]["key"] != x_tenant_key:
        raise HTTPException(403, "tenant key does not match this tenant")
    return platform.usage(tenant)


@app.get("/api/tenant-keys")
def tenant_keys() -> dict:
    return {t: c["key"] for t, c in TENANTS.items()}


@app.post("/api/reset")
def reset() -> dict:
    global platform
    platform = Platform()
    return {"ok": True}
