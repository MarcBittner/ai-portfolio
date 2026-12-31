from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from . import estate, kit, lab, policy

app = FastAPI(title="LLM access desk")
STATIC = Path(__file__).parent / "static"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Ask(Strict):
    team: Literal["tax-automation", "audit-analytics", "advisory-labs"]
    provider: Literal["openai", "claude"]
    tier: Literal["small", "large"]
    env: Literal["dev", "prod"]
    data: Literal["public", "internal", "confidential"]
    peak_rpm: int = Field(ge=1, le=10000)
    calls_per_day: int = Field(ge=1, le=1_000_000)
    input_tokens: int = Field(ge=1, le=200_000)
    output_tokens: int = Field(ge=1, le=32_000)
    budget_usd: float = Field(ge=1, le=1e9)
    owner: str = Field(max_length=40)
    backup: str = Field(max_length=40)
    store: Literal["vault", "env-file", "code"]
    redaction: bool
    create_group: bool = False


class Burst(Strict):
    burst: int = Field(ge=1, le=2000)
    limit_per_min: int = Field(ge=6, le=10000)


class Fixes(Strict):
    applied: list[str] = Field(default_factory=list, max_length=40)


@app.exception_handler(RequestValidationError)
def bad_input(_: Request, e: RequestValidationError):
    bad = "; ".join(f"{'.'.join(map(str, x['loc'][1:])) or 'request'}: {x['msg']}" for x in e.errors()[:4])
    return JSONResponse({"detail": f"Not accepted. {bad}"}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/setup")
def setup():
    return {"samples": policy.SAMPLES, "directory": policy.DIRECTORY, "models": policy.MODELS}


@app.post("/api/review")
def review(ask: Ask):
    q = ask.model_dump()
    created = q.pop("create_group")
    found = policy.checks(q)
    if created:
        for c in found:
            if c["id"] == "group":
                c.update(ok=True, fix="", found=f"Group: sg-ai-{q['team']} (created, pushed by SCIM)")
    ready = all(c["ok"] for c in found)
    return {"checks": found, "ready": ready, "fixed": policy.fixed(q), "limits": policy.limits(q),
            "compare": [policy.cost(q, t) for t in ("small", "large")],
            "files": kit.build(q) if ready else {}}


@app.post("/api/lab")
def run_lab(b: Burst):
    return {"rows": lab.compare(b.burst, b.limit_per_min)}


@app.post("/api/reconcile")
def reconcile(f: Fixes):
    now = estate.apply(estate.keys(), f.applied)
    found = estate.findings(now)
    return {"keys": now, "findings": found, "script": estate.script(found)}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
