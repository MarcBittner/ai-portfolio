import threading
import time
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from itgd import __version__, blast, drift, evaluation, gateway, lifecycle, narrate, onboard, tenant, tokens

STATIC = Path(__file__).parent / "static"
COUNTERS = {"drift_runs": 0, "token_checks": 0, "simulations": 0, "model_calls": 0, "narrations_rejected": 0}
JOBS: dict[str, dict] = {}
_lock = threading.Lock()

app = FastAPI(title="okta-app-onboarding-gate", version=__version__)


class TokenIn(BaseModel):
    sample: str | None = None
    kind: str | None = None
    raw: str | None = Field(default=None, max_length=8000)


class OnboardIn(BaseModel):
    sample: str


class NarrateIn(BaseModel):
    kind: str
    ref: str


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _run_narration(job: str, facts: dict, visitor: str) -> None:
    try:
        g = gateway.chat(*narrate.build_prompt(facts), visitor, max_tokens=90)
    except RuntimeError as e:
        JOBS[job] = {"state": "done", "used": False, "note": f"Model not used: {e}."}
        return
    with _lock:
        COUNTERS["model_calls"] += 1
    out = {"state": "done", "tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        JOBS[job] = out | {"used": False, "note": "The gateway answered from its offline tier (no language model); the code-written text is kept."}
        return
    ok, why = narrate.verify(g["text"], facts)
    if not ok:
        with _lock:
            COUNTERS["narrations_rejected"] += 1
    JOBS[job] = out | {"used": ok, "text": g["text"], "check": why, "rejected": not ok}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "classes": len(drift.CLASSES)}


@app.get("/api/state")
def state() -> dict:
    return {"samples": [{"id": k, "title": v[0], "kind": v[1], "raw": v[2]} for k, v in tokens.SAMPLES.items()],
            "changes": [{"id": k, "title": v["title"]} for k, v in blast.CHANGES.items()],
            "gateway": bool(gateway.URL), "as_of": tenant.AS_OF}


@app.get("/api/onboard/samples")
def onboard_samples() -> dict:
    return {"samples": [{"id": k, "title": v["title"], "app": v["app"]} for k, v in onboard.SAMPLES.items()]}


@app.post("/api/onboard")
def onboard_run(body: OnboardIn) -> dict:
    s = onboard.SAMPLES.get(body.sample)
    if not s:
        raise HTTPException(404, "unknown sample")
    return onboard.check(s["app"])


@app.get("/api/drift")
def drift_report() -> dict:
    with _lock:
        COUNTERS["drift_runs"] += 1
    live = tenant.snapshot()
    findings = drift.detect(live)
    for f in findings:
        f["ticket"] = f"{f['title']} on {f['subject']}: {f['evidence']}. {f['fix']}"
    return {"findings": findings, "classes": {k: v[0] for k, v in drift.CLASSES.items()},
            "checked": {"policies": len(live["policies"]), "apps": len(live["apps"]), "non_human": len(live["nhi"])}}


@app.get("/api/lifecycle")
def lifecycle_report() -> dict:
    return lifecycle.reconcile()


@app.post("/api/blast/{change_id}")
def blast_run(change_id: str) -> dict:
    if change_id not in blast.CHANGES:
        raise HTTPException(404, "unknown change")
    with _lock:
        COUNTERS["simulations"] += 1
    return blast.simulate(change_id)


@app.post("/api/token")
def token_check(body: TokenIn) -> dict:
    if body.sample:
        s = tokens.SAMPLES.get(body.sample)
        if not s:
            raise HTTPException(404, "unknown sample")
        kind, raw = s[1], s[2]
    elif body.kind in ("saml", "oidc") and body.raw:
        kind, raw = body.kind, body.raw
    else:
        raise HTTPException(422, "give a sample id, or kind (saml|oidc) and raw")
    try:
        r = tokens.diagnose(kind, raw)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    with _lock:
        COUNTERS["token_checks"] += 1
    return r | {"sample": body.sample}


@app.post("/api/narrate")
def narrate_run(body: NarrateIn, request: Request) -> dict:
    try:
        facts = narrate.facts_for(body.kind, body.ref, tenant.snapshot())
    except KeyError as e:
        raise HTTPException(404, "nothing to narrate for that reference") from e
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 50:
        JOBS.pop(next(iter(JOBS)))
    threading.Thread(target=_run_narration, args=(job, facts, _visitor(request)), daemon=True).start()
    return {"job": job}


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@lru_cache(maxsize=1)
def _eval() -> dict:
    return evaluation.evaluate()


@app.get("/api/eval")
def eval_report() -> dict:
    return _eval()


@app.get("/api/metrics")
def metrics() -> dict:
    return COUNTERS | {"time": int(time.time())}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
