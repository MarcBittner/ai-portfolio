import threading
import time
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from rird import __version__, draft, engine, gateway
from rird.library import AS_OF, FACTORS, INCIDENTS, NEW_IDS

STATIC = Path(__file__).parent / "static"
JOBS: dict[str, dict] = {}
COUNTERS = {"views": 0, "model_calls": 0, "drafts_rejected": 0}
_lock = threading.Lock()

app = FastAPI(title="repeat-incident-review-desk", version=__version__)


class Text(BaseModel):
    text: str = Field(max_length=400)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _inc(iid: str) -> dict:
    inc = engine.BY_ID.get(iid)
    if not inc:
        raise HTTPException(404, "unknown incident")
    return inc


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "incidents": len(INCIDENTS)}


@app.get("/api/state")
def state() -> dict:
    return {"gateway": bool(gateway.URL), "as_of": AS_OF.isoformat(), "factors": FACTORS,
            "incidents": [{"id": i["id"], "date": i["date"].isoformat(), "sev": i["sev"], "team": i["team"], "title": i["title"],
                           "new": i["id"] in NEW_IDS, "verdict": engine.analyse(i)["verdict"]} for i in INCIDENTS],
            "open_actions": engine.open_actions()}


@app.get("/api/incident/{iid}")
def incident(iid: str) -> dict:
    inc = _inc(iid)
    with _lock:
        COUNTERS["views"] += 1
    a = engine.analyse(inc)
    return a | {"facts": draft.facts(a), "soc2": engine.soc2(inc), "agent_review": engine.agent_review(inc)}


@app.get("/api/oncall")
def oncall() -> list[dict]:
    return engine.oncall()


@app.post("/api/lint")
def lint(body: Text) -> dict:
    return engine.lint_action(body.text)


def _spawn(fn) -> dict:
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 80:
        JOBS.pop(next(iter(JOBS)))

    def work():
        try:
            JOBS[job] = fn()
        except Exception as e:
            JOBS[job] = {"state": "done", "ok": False, "note": f"Model step failed ({type(e).__name__}). The plain text from the data stands."}

    threading.Thread(target=work, daemon=True).start()
    return {"job": job}


@app.post("/api/draft/{iid}")
def make_draft(iid: str, request: Request) -> dict:
    a = engine.analyse(_inc(iid))
    visitor = _visitor(request)

    def work():
        try:
            g = gateway.chat(*draft.prompt(a), visitor, max_tokens=90)
        except RuntimeError as e:
            return {"state": "done", "ok": False, "note": f"Model not used: {e}. The plain text from the data stands."}
        with _lock:
            COUNTERS["model_calls"] += 1
        meta = {"tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
        if g["tier"] == "offline":
            return {"state": "done", "ok": False, "model": meta,
                    "note": "The gateway answered from its offline tier (no language model). The plain text from the data stands."}
        ok, why = draft.verify(g["text"], a)
        if not ok:
            with _lock:
                COUNTERS["drafts_rejected"] += 1
        return {"state": "done", "ok": ok, "model": meta, "text": g["text"], "check": why,
                "note": "" if ok else f"Draft rejected by the check: {why}. The plain text from the data stands."}

    return _spawn(work)


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


def guard_cases() -> list[dict]:
    n1, n2, n4 = (engine.analyse(engine.BY_ID[i]) for i in ("N1", "N2", "N4"))
    cases = [
        ("process: good", draft.verify("This repeats [P01] because the vendor limit [A01] was never verified. Verification adds the limit and a load test that proves it.", n1), True),
        ("process: blames a person", draft.verify("Human error again [P01] [A01]. Verification adds a limit.", n1), False),
        ("process: skips the open action", draft.verify("This repeats [P05]. Verification adds a limit and a test.", n1), False),
        ("process: invented figure", draft.verify("This repeats [P01] with [A01] open for 300 days. Verification adds a limit.", n1), False),
        ("process: cites unknown action", draft.verify("This repeats [P01] and [A99]. Verification adds a limit.", n1), False),
        ("process: wrong team", draft.verify("This repeats [P01] with [A01] open. Platform adds a limit.", n1), False),
        ("recurrence: good", draft.verify("The fix [A09] was verified but its check covered only internal certificates [P09]. Platform adds a coverage check that compares the inventory with live endpoints.", n2), True),
        ("recurrence: no reason", draft.verify("Certificates expired again [P09] despite [A09]. Platform adds an alert.", n2), False),
        ("new: good", draft.verify("Event ordering was never guaranteed. Platform adds an ordering check at the consumer.", n4), True),
        ("new: claims a repeat", draft.verify("This repeats [P09]. Platform adds an ordering check.", n4), False),
        ("new: names no mechanism", draft.verify("Event ordering was never guaranteed. Platform will do better.", n4), False),
    ]
    return [{"case": n, "ok": r[0] == want, "accepted": r[0], "reason": r[1]} for n, r, want in cases]


@lru_cache(maxsize=1)
def _check() -> dict:
    return {"eval": engine.evalset(), "lint": engine.lint_cases(), "guards": guard_cases()}


@app.get("/api/check")
def check() -> dict:
    return _check()


@app.get("/api/metrics")
def metrics() -> dict:
    return COUNTERS | {"time": int(time.time())}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
