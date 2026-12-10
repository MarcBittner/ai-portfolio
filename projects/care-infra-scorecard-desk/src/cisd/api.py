import threading
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from cisd import __version__, ai, engine, gateway
from cisd.data import CLASSES, INCIDENTS, SLO_WINDOW_DAYS, TEAM_WEEKS

STATIC = Path(__file__).parent / "static"
JOBS: dict[str, dict] = {}
COUNTERS = {"model_calls": 0, "replies_rejected": 0, "approvals": 0, "approvals_blocked": 0}
_lock = threading.Lock()

app = FastAPI(title="care-infra-scorecard-desk", version=__version__)

BY_ID = {i["id"]: i for i in INCIDENTS}


class Plan(BaseModel):
    # incident id -> final label as shown to the reviewer; the server holds no per-visitor state
    labels: dict[str, str | None] = Field(default_factory=dict, max_length=20)
    weeks: int = Field(TEAM_WEEKS, ge=0, le=200)
    accepted: dict[str, str] = Field(default_factory=dict, max_length=20)


def _labels(raw: dict) -> dict:
    return {k: v for k, v in raw.items() if k in BY_ID and v in CLASSES}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _count(key: str) -> None:
    with _lock:
        COUNTERS[key] += 1


def _spawn(fn) -> dict:
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 200:
        JOBS.pop(next(iter(JOBS)))

    def work():
        try:
            JOBS[job] = {"state": "done"} | fn()
        except Exception as e:
            JOBS[job] = {"state": "done", "failed": f"model step failed ({type(e).__name__})"}

    threading.Thread(target=work, daemon=True).start()
    return {"job": job}


def _ask(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[str | None, dict]:
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens=max_tokens)
    except RuntimeError as e:
        return None, {"note": f"Model not used: {e}"}
    _count("model_calls")
    meta = {"tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        return None, {"model": meta, "note": "The gateway answered from its offline tier (no language model)"}
    return g["text"], {"model": meta}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "incidents": len(INCIDENTS)}


@app.get("/api/state")
def state() -> dict:
    rules = {i["id"]: engine.baseline(i["text"]) for i in INCIDENTS}
    return {"gateway": bool(gateway.URL), "classes": CLASSES, "weeks": TEAM_WEEKS,
            "incidents": [{k: i[k] for k in ("id", "domain", "minutes", "text")} | engine.resolve(None, rules[i["id"]])
                          for i in INCIDENTS],
            "slo_window_days": SLO_WINDOW_DAYS, "risks": engine.risks(), "oncall": engine.oncall(), "ownership": engine.ownership_gaps()}


@app.post("/api/read/{iid}")
def read(iid: str, request: Request) -> dict:
    inc = BY_ID.get(iid)
    if not inc:
        raise HTTPException(404, "unknown incident")
    visitor = _visitor(request)

    def work():
        text, meta = _ask(ai.CLASSIFY, inc["text"], visitor, 6)
        label = engine.parse_label(text) if text else None
        if text and not label and "unclear" not in text.lower():
            _count("replies_rejected")
            meta["note"] = f"Reply is not one of the types: {text[:60]!r}"
        verdict = engine.resolve(label, engine.baseline(inc["text"]))
        return meta | verdict | {"model_label": label or ("unclear" if text else None), "truth": inc["truth"]}

    return _spawn(work)


@app.post("/api/plan")
def plan(body: Plan) -> dict:
    labels = _labels(body.labels)
    return engine.roadmap(labels, body.weeks) | {"scorecard": engine.scorecard(labels)}


@app.post("/api/memo/{rid}")
def memo(rid: str, body: Plan, request: Request) -> dict:
    items = {i["id"]: i for i in engine.roadmap(_labels(body.labels), body.weeks)["items"]}
    item = items.get(rid)
    if not item:
        raise HTTPException(404, "unknown initiative")
    visitor = _visitor(request)

    def work():
        text, meta = _ask(ai.MEMO, ai.facts(item), visitor, 90)
        if not text:
            return meta | {"facts": ai.facts(item)}
        why = ai.verify_memo(text, item)
        if why:
            _count("replies_rejected")
        return meta | {"facts": ai.facts(item), "text": text, "accepted": not why, "check": why}

    return _spawn(work)


@app.post("/api/approve")
def approve(body: Plan) -> dict:
    labels = _labels(body.labels)
    p = engine.roadmap(labels, body.weeks)
    res = engine.approve(p, [i for i in BY_ID if i not in labels], body.accepted)
    _count("approvals" if res["approved"] else "approvals_blocked")
    if res["approved"]:
        res["yaml"] = engine.plan_yaml(p, body.accepted)
    return res


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@app.get("/api/check")
def check() -> dict:
    return engine.evaluate()


@app.get("/api/metrics")
def metrics() -> dict:
    return COUNTERS | {"time": int(time.time())}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
