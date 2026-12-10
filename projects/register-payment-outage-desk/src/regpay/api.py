from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from regpay import __version__, sim, triage

app = FastAPI(title="Register payment outage desk", version=__version__)
PAGE = Path(__file__).parent / "static" / "index.html"


class RunIn(BaseModel):
    same_key_on_retry: bool = True
    check_before_switch: bool = True
    offline_limit_cents: int = Field(7500, ge=0, le=50000)
    seed: int = Field(7, ge=0, le=10_000)


class TriageIn(BaseModel):
    message: str = Field(min_length=3, max_length=300)


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.post("/api/run")
def run(body: RunIn):
    policy = sim.Policy(
        body.same_key_on_retry, body.check_before_switch, body.offline_limit_cents
    )
    return sim.run(policy, body.seed)


@app.get("/api/samples")
def samples():
    return {"samples": triage.SAMPLES}


@app.post("/api/triage")
def triage_message(body: TriageIn, request: Request):
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return triage.triage(body.message, visitor)
