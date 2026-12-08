import threading
import time
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from psrw import __version__, evaluation, gateway, review, triage
from psrw.review import BY_ID, THREATS

STATIC = Path(__file__).parent / "static"
SET = evaluation.SET
SAMPLES = [{"id": d["id"], "title": d["title"], "text": d["text"]} for d in SET["designs"]]
REPORTS = [{k: v for k, v in r.items() if k != "gold"} for r in SET["reports"]]
COUNTERS = {"reviews": 0, "triages": 0, "model_calls": 0, "narrations_rejected": 0}
JOBS: dict[str, dict] = {}
_lock = threading.Lock()

app = FastAPI(title="product-security-review-workbench", version=__version__)


class DesignIn(BaseModel):
    text: str = Field(min_length=20, max_length=4000)
    use_model: bool = False


class TriageIn(BaseModel):
    use_model: bool = False


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _narrate(job: str, system: str, prompt: str, verify, visitor: str) -> None:
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens=110)
    except RuntimeError as e:
        JOBS[job] = {"state": "done", "used": False, "note": f"Model not used: {e}."}
        return
    with _lock:
        COUNTERS["model_calls"] += 1
    out = {"state": "done", "tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        JOBS[job] = out | {"used": False, "note": "The gateway answered from its offline tier (no language model); the code-written summary is kept."}
        return
    ok, why = verify(g["text"])
    if not ok:
        with _lock:
            COUNTERS["narrations_rejected"] += 1
    JOBS[job] = out | {"used": ok, "text": g["text"], "check": why, "rejected": not ok}


def _start(system: str, prompt: str, verify, visitor: str) -> str:
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 50:
        JOBS.pop(next(iter(JOBS)))
    threading.Thread(target=_narrate, args=(job, system, prompt, verify, visitor), daemon=True).start()
    return job


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "threats": len(THREATS)}


@app.get("/api/state")
def state() -> dict:
    return {"samples": SAMPLES, "reports": REPORTS, "gateway": bool(gateway.URL),
            "threats": [{"id": t["id"], "title": t["title"], "severity": t["severity"], "paved_road": t["paved_road"]}
                        for t in THREATS]}


@app.post("/api/review")
def review_design(body: DesignIn, request: Request) -> dict:
    r = review.review(body.text)
    with _lock:
        COUNTERS["reviews"] += 1
    out = r.public() | {"summary": review.fallback_summary(r)}
    if body.use_model and r.gaps:
        out["job"] = _start(*review.build_prompt(r), lambda t: review.verify_narration(t, r), _visitor(request))
    return out


@app.post("/api/triage")
def triage_batch(body: TriageIn, request: Request) -> dict:
    t = triage.triage(REPORTS)
    with _lock:
        COUNTERS["triages"] += 1
    out = t | {"note": triage.fallback_note(t)}
    if body.use_model and t["systemic"]:
        out["job"] = _start(*triage.build_prompt(t), lambda x: triage.verify_narration(x, t), _visitor(request))
    return out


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
    return _eval() | {"threat_titles": {k: v["title"] for k, v in BY_ID.items()}}


@app.get("/api/metrics")
def metrics() -> dict:
    return COUNTERS | {"time": int(time.time())}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
