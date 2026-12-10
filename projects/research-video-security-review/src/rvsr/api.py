import threading
import uuid
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from rvsr import __version__, gateway, review

STATIC = Path(__file__).parent / "static"
JOBS: dict[str, dict] = {}

app = FastAPI(title="research-video-security-review", version=__version__)


class DesignIn(BaseModel):
    text: str = Field(min_length=20, max_length=4000)
    use_model: bool = False


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _narrate(job: str, r: dict, visitor: str) -> None:
    try:
        g = gateway.chat(*review.build_prompt(r), visitor, max_tokens=110)
    except RuntimeError as e:
        JOBS[job] = {"state": "done", "used": False, "note": f"Model not used: {e}."}
        return
    out = {"state": "done", "tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        JOBS[job] = out | {"used": False, "note": "No language model answered; the code-written note is kept."}
        return
    ok, why = review.verify_narration(g["text"], r)
    JOBS[job] = out | {"used": ok, "text": g["text"], "check": why}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "risks": len(review.THREATS)}


@app.get("/api/state")
def state() -> dict:
    return {"designs": [{k: d[k] for k in ("id", "title", "text")} for d in review.DESIGNS],
            "risks": [{k: t[k] for k in ("id", "owasp", "severity", "title", "fix", "detect")} for t in review.THREATS]}


@app.post("/api/review")
def review_design(body: DesignIn, request: Request) -> dict:
    r = review.review(body.text)
    out = r | {"summary": review.fallback_summary(r)}
    if body.use_model and r["open"]:
        job = uuid.uuid4().hex[:12]
        JOBS[job] = {"state": "pending"}
        while len(JOBS) > 50:
            JOBS.pop(next(iter(JOBS)))
        threading.Thread(target=_narrate, args=(job, r, _visitor(request)), daemon=True).start()
        out["job"] = job
    return out


@app.get("/api/report")
def report() -> dict:
    return review.risk_report(date.today())


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
