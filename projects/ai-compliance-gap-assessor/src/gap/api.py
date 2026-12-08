import threading
import time
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from gap import __version__, draft, evaluation, gateway, memo
from gap.engine import AS_OF, CONTROLS, EVIDENCE, FRAMEWORKS, SCENARIOS, STALE_DAYS, age_days, assess

STATIC = Path(__file__).parent / "static"
ASSESSMENTS: dict[str, dict] = {}
JOBS: dict[str, dict] = {}
AUDIT: list[dict] = []
COUNTERS = {"assessments": 0, "model_calls": 0, "drafts_rejected": 0, "decisions": 0}
_lock = threading.Lock()
MAX_KEPT = 60

app = FastAPI(title="ai-compliance-gap-assessor", version=__version__)


class Assess(BaseModel):
    text: str = Field(min_length=15, max_length=700)


class Decide(BaseModel):
    control: str
    action: str = Field(pattern="^(accept|edit|reject)$")
    text: str = Field(default="", max_length=500)
    reviewer: str = Field(default="Reviewer", max_length=40)
    use_draft: bool = False


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _get(aid: str) -> dict:
    if aid not in ASSESSMENTS:
        raise HTTPException(404, "unknown assessment")
    return ASSESSMENTS[aid]


def _view(a: dict) -> dict:
    open_ids = [f["control"] for f in a["findings"] if f["priority"] and f["control"] not in a["decisions"]]
    return {"id": a["id"], "text": a["text"], "findings": a["findings"], "summary": a["summary"],
            "decisions": a["decisions"], "undecided": open_ids, "drafts": a["drafts"]}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "controls": len(CONTROLS)}


@app.get("/api/state")
def state() -> dict:
    return {"as_of": AS_OF.isoformat(), "scenarios": SCENARIOS, "frameworks": FRAMEWORKS,
            "controls": len(CONTROLS), "evidence": len(EVIDENCE), "gateway": bool(gateway.URL),
            "stale_days": STALE_DAYS}


@app.get("/api/controls")
def controls() -> list[dict]:
    return CONTROLS


@app.get("/api/evidence")
def evidence() -> list[dict]:
    return [e | {"age_days": age_days(e["date"]), "stale": e["kind"] == "operating" and age_days(e["date"]) > STALE_DAYS}
            for e in EVIDENCE]


@app.post("/api/assess")
def run_assess(body: Assess) -> dict:
    out = assess(body.text.strip())
    a = {"id": uuid.uuid4().hex[:10], "text": body.text.strip(), **out, "decisions": {}, "drafts": {}}
    with _lock:
        ASSESSMENTS[a["id"]] = a
        while len(ASSESSMENTS) > MAX_KEPT:
            ASSESSMENTS.pop(next(iter(ASSESSMENTS)))
        COUNTERS["assessments"] += 1
    return _view(a)


def _model_draft(a: dict, f: dict, visitor: str) -> dict:
    system, prompt = draft.build_prompt(f)
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens=60)
    except RuntimeError as e:
        return {"state": "done", "ok": False, "note": f"Model not used: {e}. The standard remediation text stands."}
    with _lock:
        COUNTERS["model_calls"] += 1
    meta = {"tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        return {"state": "done", "ok": False, "model": meta,
                "note": "The gateway answered from its offline tier (no language model). The standard remediation text stands."}
    ok, why = draft.verify_draft(g["text"], f)
    if not ok:
        with _lock:
            COUNTERS["drafts_rejected"] += 1
    return {"state": "done", "ok": ok, "model": meta, "text": g["text"], "check": why,
            "note": "" if ok else f"Draft rejected by the check: {why}. The standard remediation text stands."}


@app.post("/api/assess/{aid}/draft/{cid}")
def start_draft(aid: str, cid: str, request: Request) -> dict:
    a = _get(aid)
    f = next((x for x in a["findings"] if x["control"] == cid and x["priority"]), None)
    if not f:
        raise HTTPException(404, "no open finding for that control")
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 80:
        JOBS.pop(next(iter(JOBS)))
    visitor = _visitor(request)

    def work():
        res = _model_draft(a, f, visitor)
        if res.get("ok"):
            a["drafts"][cid] = res
        JOBS[job] = res

    threading.Thread(target=work, daemon=True).start()
    return {"job": job}


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@app.post("/api/assess/{aid}/decide")
def decide(aid: str, body: Decide) -> dict:
    a = _get(aid)
    f = next((x for x in a["findings"] if x["control"] == body.control and x["priority"]), None)
    if not f:
        raise HTTPException(404, "no open finding for that control")
    dr = a["drafts"].get(body.control)
    if body.action == "edit" and len(body.text.strip()) < 5:
        raise HTTPException(422, "an edit needs text")
    if body.action == "reject":
        text, source = "Finding rejected: " + (body.text.strip() or "reviewer disagrees with the preliminary assessment."), "reviewer"
    elif body.action == "edit":
        text, source = body.text.strip(), "reviewer edit"
    elif body.use_draft and dr:
        text, source = dr["text"], f"model draft ({dr['model']['tier']} tier), reviewed"
    else:
        text, source = f["remediation"], "standard text, reviewed"
    rec = {"action": body.action, "text": text, "reviewer": body.reviewer.strip() or "Reviewer", "source": source}
    a["decisions"][body.control] = rec
    with _lock:
        COUNTERS["decisions"] += 1
        AUDIT.append({"ts": int(time.time()), "assessment": aid, "control": body.control, **rec})
        del AUDIT[:-200]
    return _view(a)


@app.get("/api/assess/{aid}/memo", response_class=PlainTextResponse)
def get_memo(aid: str) -> str:
    a = _get(aid)
    pending = [f["control"] for f in a["findings"] if f["priority"] and f["control"] not in a["decisions"]]
    if pending:
        raise HTTPException(409, "reviewer decisions missing for: " + ", ".join(pending))
    return memo.build(a)


@app.get("/api/audit")
def audit() -> list[dict]:
    return AUDIT[::-1]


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
