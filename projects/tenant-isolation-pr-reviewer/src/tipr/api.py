import threading
import time
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from tipr import __version__, agentguard, evaluation, gateway, review
from tipr.replay import replay

STATIC = Path(__file__).parent / "static"
PRS = evaluation.PRS
SCENARIOS = {s["id"]: s for s in evaluation.SCENARIOS}
COUNTERS = {"reviews": 0, "guards": 0, "model_calls": 0, "narrations_rejected": 0}
JOBS: dict[str, dict] = {}
_lock = threading.Lock()

app = FastAPI(title="tenant-isolation-pr-reviewer", version=__version__)


class ReviewIn(BaseModel):
    diff: str = Field(min_length=20, max_length=6000)
    use_model: bool = False


class GuardIn(BaseModel):
    scenario: str | None = None
    tool_output: str | None = Field(default=None, max_length=2000)
    role: str = "viewer"


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _narrate(job: str, r: dict, visitor: str) -> None:
    try:
        g = gateway.chat(*review.build_prompt(r), visitor, max_tokens=90)
    except RuntimeError as e:
        JOBS[job] = {"state": "done", "used": False, "note": f"Model not used: {e}."}
        return
    with _lock:
        COUNTERS["model_calls"] += 1
    out = {"state": "done", "tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        JOBS[job] = out | {"used": False, "note": "The gateway answered from its offline tier (no language model); the code-written summary is kept."}
        return
    ok, why = review.verify_narration(g["text"], r)
    if not ok:
        with _lock:
            COUNTERS["narrations_rejected"] += 1
    JOBS[job] = out | {"used": ok, "text": g["text"], "check": why, "rejected": not ok}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "classes": len(review.CLASSES)}


@app.get("/api/state")
def state() -> dict:
    return {"prs": [{"id": p["id"], "title": p["title"], "diff": p["diff"]} for p in PRS],
            "scenarios": [{"id": s["id"], "title": s["title"], "tool_output": s["tool_output"], "role": s["session"]["role"]}
                          for s in SCENARIOS.values()],
            "gateway": bool(gateway.URL), "egress_allow": list(agentguard.EGRESS_ALLOW)}


@app.post("/api/review")
def review_pr(body: ReviewIn, request: Request) -> dict:
    r = review.review(body.diff)
    with _lock:
        COUNTERS["reviews"] += 1
    out = r | {"summary": review.fallback_summary(r), "replays": replay(body.diff)}
    if body.use_model and r["findings"]:
        job = uuid.uuid4().hex[:12]
        JOBS[job] = {"state": "pending"}
        while len(JOBS) > 50:
            JOBS.pop(next(iter(JOBS)))
        threading.Thread(target=_narrate, args=(job, r, _visitor(request)), daemon=True).start()
        out["job"] = job
    return out


@app.post("/api/guard")
def guard(body: GuardIn) -> dict:
    if body.scenario:
        s = SCENARIOS.get(body.scenario)
        if not s:
            raise HTTPException(404, "unknown scenario")
    elif body.tool_output:
        s = {"id": "custom", "session": {"org": "org_a", "role": body.role if body.role in ("viewer", "editor") else "viewer",
                                         "tools": ["run_sql", "make_chart"]},
             "user_request": "Summarize this notebook.", "tool_output": body.tool_output}
    else:
        raise HTTPException(422, "give a scenario id or tool_output")
    with _lock:
        COUNTERS["guards"] += 1
    return agentguard.run(s) | {"session": s["session"], "tool_output": s["tool_output"],
                                "naive_agent": "calls" not in s}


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
