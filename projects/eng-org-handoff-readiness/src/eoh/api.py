import threading
import time
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from eoh import __version__, draft, engine, gateway
from eoh.library import DECISIONS, FIXES, RELEASES, SYSTEMS

STATIC = Path(__file__).parent / "static"
JOBS: dict[str, dict] = {}
COUNTERS = {"views": 0, "model_calls": 0, "drafts_rejected": 0}
_lock = threading.Lock()

app = FastAPI(title="eng-org-handoff-readiness", version=__version__)


class Done(BaseModel):
    done: list[str] = Field(default_factory=list, max_length=len(FIXES))


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _done(body: Done) -> set[str]:
    bad = [d for d in body.done if d not in FIXES]
    if bad:
        raise HTTPException(422, f"unknown fix {bad[0]}")
    return set(body.done)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "systems": len(SYSTEMS)}


@app.get("/api/state")
def state() -> dict:
    return {"gateway": bool(gateway.URL), "fixes": FIXES, "releases": RELEASES,
            "decisions": {k: {"title": v["title"], "facts": v["facts"]} for k, v in DECISIONS.items()}}


@app.post("/api/readiness")
def readiness(body: Done) -> dict:
    with _lock:
        COUNTERS["views"] += 1
    return engine.readiness(_done(body))


@app.get("/api/gates")
def gates() -> dict:
    return {"eval": [engine.eval_gate(r) for r in RELEASES], "recon": engine.recon_gate()}


@app.get("/api/hiring")
def hiring() -> dict:
    return engine.calibration()


def _model_call(system: str, prompt: str, visitor: str) -> tuple[dict | None, dict]:
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens=70)
    except RuntimeError as e:
        return None, {"state": "done", "ok": False, "note": f"Model not used: {e}. The plain text from the data stands."}
    with _lock:
        COUNTERS["model_calls"] += 1
    meta = {"tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        return None, {"state": "done", "ok": False, "model": meta,
                      "note": "The gateway answered from its offline tier (no language model). The plain text from the data stands."}
    return g, {"state": "done", "model": meta}


def _finish(g: dict, base: dict, ok: bool, why: str) -> dict:
    if not ok:
        with _lock:
            COUNTERS["drafts_rejected"] += 1
    return base | {"ok": ok, "text": g["text"], "check": why,
                   "note": "" if ok else f"Draft rejected by the check: {why}. The plain text from the data stands."}


def _spawn(fn) -> dict:
    job = uuid.uuid4().hex[:12]
    JOBS[job] = {"state": "pending"}
    while len(JOBS) > 80:
        JOBS.pop(next(iter(JOBS)))

    def work():
        try:
            JOBS[job] = fn()
        except Exception as e:
            JOBS[job] = {"state": "done", "ok": False, "note": f"Model step failed ({type(e).__name__}). The plain text stands."}

    threading.Thread(target=work, daemon=True).start()
    return {"job": job}


@app.post("/api/step/{sid}")
def step(sid: str, body: Done, request: Request) -> dict:
    systems = {s["id"]: s for s in engine.apply_fixes(SYSTEMS, _done(body))}
    if sid not in systems:
        raise HTTPException(404, "unknown system")
    s = systems[sid]
    found = [f for f in engine.findings([s]) if f["system"] == sid]
    if not found:
        return {"facts": f"{s['name']} has no open findings.", "job": None}
    visitor = _visitor(request)

    def work():
        g, base = _model_call(*draft.step_prompt(s, found), visitor)
        if g is None:
            return base | {"facts": draft.step_facts(s, found)}
        return _finish(g, base, *draft.verify_step(g["text"], s, found)) | {"facts": draft.step_facts(s, found)}

    return {"facts": draft.step_facts(s, found)} | _spawn(work)


@app.post("/api/decision/{did}")
def decision(did: str, request: Request) -> dict:
    if did not in DECISIONS:
        raise HTTPException(404, "unknown decision")
    visitor = _visitor(request)

    def work():
        g, base = _model_call(*draft.adr_prompt(DECISIONS[did]), visitor)
        return base if g is None else _finish(g, base, *draft.verify_adr(g["text"], did))

    return _spawn(work)


@app.post("/api/debrief/{cid}")
def debrief(cid: str, request: Request) -> dict:
    cal = engine.calibration()
    c = next((x for x in cal["candidates"] if x["id"] == cid), None)
    if not c:
        raise HTTPException(404, "unknown candidate")
    visitor = _visitor(request)
    facts = draft.debrief_facts(c, cal["need"], cal["bar"])

    def work():
        g, base = _model_call(*draft.debrief_prompt(c, cal["need"], cal["bar"]), visitor)
        return (base if g is None else _finish(g, base, *draft.verify_debrief(g["text"], c, cal["need"], cal["bar"]))) | {"facts": facts}

    return {"facts": facts} | _spawn(work)


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@lru_cache(maxsize=1)
def _check() -> dict:
    rows = engine.selftest()
    return {"selftest": rows, "selftest_ok": all(r["ok"] for r in rows), "eval": engine.evalset(), "guards": draft_guard_cases()}


def draft_guard_cases() -> list[dict]:
    s = {s["id"]: s for s in SYSTEMS}["S08"]
    found = [f for f in engine.findings([s]) if f["system"] == "S08"]
    c = next(x for x in engine.calibration()["candidates"] if x["id"] == "C1")
    cal = engine.calibration()
    cases = [
        ("step: good", draft.verify_step("Platform should name an owner for the partner portal and write its runbook.", s, found), True),
        ("step: invented figure", draft.verify_step("Platform should fix this within 14 days.", s, found), False),
        ("step: weakens the control", draft.verify_step("Platform should waive the audit log for now.", s, found), False),
        ("step: wrong team", draft.verify_step("Data should name an owner.", s, found), False),
        ("decision: good", draft.verify_adr("The vendor agreement is unsigned [D1a] and a leak was measured [D1c].", "D1"), True),
        ("decision: omits blocker", draft.verify_adr("Prompts are kept by the vendor [D1b].", "D1"), False),
        ("decision: invented fact id", draft.verify_adr("Unsigned [D1a], leak [D1c], and [D1z].", "D1"), False),
        ("decision: overstates", draft.verify_adr("It is fully safe [D1a] [D1c].", "D1"), False),
        ("debrief: good", draft.verify_debrief("Two votes before calibration, one after: no hire. Probe data modeling next.", c, cal["need"], cal["bar"]), True),
        ("debrief: contradicts verdict", draft.verify_debrief("Strong hire on data modeling.", c, cal["need"], cal["bar"]), False),
        ("debrief: skips weakest", draft.verify_debrief("No hire, one vote after calibration.", c, cal["need"], cal["bar"]), False),
    ]
    return [{"case": n, "ok": r[0] == want, "accepted": r[0], "reason": r[1]} for n, r, want in cases]


@app.get("/api/check")
def check() -> dict:
    return _check()


@app.get("/api/metrics")
def metrics() -> dict:
    return COUNTERS | {"time": int(time.time())}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
