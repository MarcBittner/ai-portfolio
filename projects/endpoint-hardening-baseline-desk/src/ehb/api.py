import json
import threading
import time
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from ehb import __version__, draft, evaluation, gateway, report
from ehb.engine import BY_ID, CONTROLS, HOSTS, assess, validate_host
from ehb.guard import check_script, normalise

STATIC = Path(__file__).parent / "static"
SCANS: dict[str, dict] = {}
JOBS: dict[str, dict] = {}
AUDIT: list[dict] = []
COUNTERS = {"scans": 0, "model_calls": 0, "scripts_rejected": 0, "decisions": 0}
_lock = threading.Lock()
MAX_KEPT = 60

app = FastAPI(title="endpoint-hardening-baseline-desk", version=__version__)


class Scan(BaseModel):
    host: str = Field(default="", max_length=60)
    export: str = Field(default="", max_length=6000)


class Decide(BaseModel):
    control: str
    action: str = Field(pattern="^(approve|reject)$")
    use_draft: bool = False
    reason: str = Field(default="", max_length=300)
    reviewer: str = Field(default="Reviewer", max_length=40)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _get(sid: str) -> dict:
    if sid not in SCANS:
        raise HTTPException(404, "unknown scan")
    return SCANS[sid]


def _fail(s: dict, cid: str) -> dict:
    f = next((x for x in s["assessment"]["findings"] if x["id"] == cid and x["status"] == "fail"), None)
    if not f:
        raise HTTPException(404, "no open gap for that control")
    return f


def _view(s: dict) -> dict:
    open_ids = [f["id"] for f in s["assessment"]["findings"] if f["status"] == "fail" and f["id"] not in s["decisions"]]
    return {"id": s["id"], **s["assessment"], "decisions": s["decisions"], "undecided": open_ids, "drafts": s["drafts"]}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "controls": len(CONTROLS)}


@app.get("/api/state")
def state() -> dict:
    return {"hosts": [{"name": h["name"], "title": h["title"]} for h in HOSTS], "controls": len(CONTROLS), "gateway": bool(gateway.URL)}


@app.get("/api/host/{name}")
def host(name: str) -> dict:
    h = next((x for x in HOSTS if x["name"] == name), None)
    if not h:
        raise HTTPException(404, "unknown host")
    return h


@app.get("/api/controls")
def controls() -> list[dict]:
    return [{k: c[k] for k in ("id", "title", "severity", "soc2", "privacy", "owner", "standard", "deliver")} for c in CONTROLS]


@app.post("/api/scan")
def scan(body: Scan) -> dict:
    if body.export.strip():
        try:
            h = json.loads(body.export)
        except ValueError as e:
            raise HTTPException(422, "export is not valid JSON") from e
        err = validate_host(h)
        if err:
            raise HTTPException(422, err)
    else:
        h = next((x for x in HOSTS if x["name"] == body.host), None)
        if not h:
            raise HTTPException(404, "unknown host")
    h = dict(h)
    h["name"] = str(h["name"])[:40]
    try:
        a = assess(h)
    except (TypeError, KeyError, AttributeError) as e:
        raise HTTPException(422, "export has fields of the wrong type") from e
    s = {"id": uuid.uuid4().hex[:10], "assessment": a, "host": h, "decisions": {}, "drafts": {}}
    with _lock:
        SCANS[s["id"]] = s
        while len(SCANS) > MAX_KEPT:
            SCANS.pop(next(iter(SCANS)))
        COUNTERS["scans"] += 1
    return _view(s)


def _model_script(s: dict, f: dict, visitor: str) -> dict:
    c = BY_ID[f["id"]]
    system, prompt = draft.build_prompt(c, f)
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens=70)
    except RuntimeError as e:
        return {"state": "done", "ok": False, "note": f"Model not used: {e}. The standard script stands."}
    with _lock:
        COUNTERS["model_calls"] += 1
    meta = {"tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        return {"state": "done", "ok": False, "model": meta,
                "note": "The gateway answered from its offline tier (no language model). The standard script stands."}
    ok, why = check_script(g["text"], c)
    if not ok:
        with _lock:
            COUNTERS["scripts_rejected"] += 1
    return {"state": "done", "ok": ok, "model": meta, "text": normalise(g["text"]), "check": why,
            "note": "" if ok else f"Script rejected by the guard: {why}. The standard script stands."}


@app.post("/api/scan/{sid}/draft/{cid}")
def start_draft(sid: str, cid: str, request: Request) -> dict:
    s = _get(sid)
    f = _fail(s, cid)
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 80:
        JOBS.pop(next(iter(JOBS)))
    visitor = _visitor(request)

    def work():
        res = _model_script(s, f, visitor)
        if res.get("ok"):
            s["drafts"][cid] = res
        JOBS[job] = res

    threading.Thread(target=work, daemon=True).start()
    return {"job": job}


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@app.post("/api/scan/{sid}/decide")
def decide(sid: str, body: Decide) -> dict:
    s = _get(sid)
    f = _fail(s, body.control)
    c = BY_ID[body.control]
    dr = s["drafts"].get(body.control)
    if body.action == "reject" and len(body.reason.strip()) < 5:
        raise HTTPException(422, "a rejection needs a reason")
    if body.action == "approve":
        if body.use_draft and dr:
            script, source = dr["text"], f"model script ({dr['model']['tier']} tier), guard passed, reviewed"
        else:
            script, source = c["standard"], "standard script, reviewed"
    else:
        script, source = "", "reviewer: " + body.reason.strip()
    rec = {"action": body.action, "script": script, "source": source, "due_days": f["due_days"],
           "reviewer": body.reviewer.strip() or "Reviewer"}
    s["decisions"][body.control] = rec
    if body.action == "approve":
        fixed = {k for k, d in s["decisions"].items() if d["action"] == "approve"}
        s["assessment"] = assess(s["host"], frozenset(fixed))
    with _lock:
        COUNTERS["decisions"] += 1
        AUDIT.append({"ts": int(time.time()), "scan": sid, "host": s["host"]["name"], "control": body.control,
                      "action": rec["action"], "reviewer": rec["reviewer"], "source": source})
        del AUDIT[:-200]
    return _view(s)


@app.get("/api/scan/{sid}/report", response_class=PlainTextResponse)
def get_report(sid: str) -> str:
    s = _get(sid)
    pending = [f["id"] for f in s["assessment"]["findings"] if f["status"] == "fail" and f["id"] not in s["decisions"]]
    if pending:
        raise HTTPException(409, "reviewer decisions missing for: " + ", ".join(pending))
    return report.build(s)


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


@app.get("/collector.ps1", response_class=PlainTextResponse)
def collector() -> str:
    return (STATIC / "collector.ps1").read_text()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
