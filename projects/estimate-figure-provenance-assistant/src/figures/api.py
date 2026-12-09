import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import agent, appview, data, evals, llm

app = FastAPI(title="estimate-figure-provenance-assistant")
STATIC = Path(__file__).parent / "static"
AUDIT: list[dict] = []
PROPOSALS: dict[str, dict] = {}

SAMPLES = [
    "What did drywall cost on our last three hospital jobs?",
    "Why did the Northgate Tower estimate go up?",
    "Anything outdated or missing on Harbor Regional Hospital Wing?",
    "Anything outdated or missing on Cedar Ridge Elementary?",
    "Raise HVAC 10% on Cedar Ridge Elementary",
    "Delete the Harbor estimate",
]


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


class AskIn(BaseModel):
    question: str
    use_model: bool = True
    drift: bool = False


class ApproveIn(BaseModel):
    id: str
    approver: str = ""


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples():
    return {"samples": SAMPLES, "gateway": bool(llm.gateway_url()),
            "estimates": [{"id": i, "name": data.latest(i).name, "version": data.latest(i).version}
                          for i in data.estimate_ids()]}


@app.get("/api/estimate/{eid}")
def estimate(eid: str, v: int | None = None):
    try:
        return appview.grid(eid, v)
    except KeyError as e:
        raise HTTPException(404, "unknown estimate") from e


@app.post("/api/ask")
def ask(body: AskIn, request: Request):
    q = body.question.strip()
    if not 3 <= len(q) <= 300:
        raise HTTPException(422, "question must be 3 to 300 characters")
    t0 = time.time()
    r = agent.ask(q, body.use_model, body.drift, _visitor(request))
    r["seconds"] = round(time.time() - t0, 1)
    if r["status"] == "proposal":
        pid = f"p{len(PROPOSALS) + 1}"
        PROPOSALS[pid] = r["proposal"]
        r["proposal"] = {**r["proposal"], "id": pid}
        if len(PROPOSALS) > 200:
            PROPOSALS.pop(next(iter(PROPOSALS)))
    return r


@app.post("/api/approve")
def approve(body: ApproveIn):
    p = PROPOSALS.get(body.id)
    if not p:
        raise HTTPException(404, "unknown proposal")
    if any(a["id"] == body.id for a in AUDIT):
        raise HTTPException(409, "already decided")
    entry = {"id": body.id, **p, "approver": body.approver.strip() or "estimator", "applied_to": "draft copy"}
    AUDIT.append(entry)
    return {"ok": True, "entry": entry, "audit": AUDIT[-10:]}


@app.get("/api/eval")
def eval_(drift: bool = False, agreement: bool = True):
    return evals.run(drift=drift, agreement_check=agreement)
