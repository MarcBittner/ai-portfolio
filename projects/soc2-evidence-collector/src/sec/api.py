import json
import threading
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from sec import __version__, controls, draft, evals, gateway, intake
from sec.snapshot import baseline

STATIC = Path(__file__).parent / "static"
RUNS: dict[str, dict] = {}
CASES: dict[str, dict] = {}
JOBS: dict[str, dict] = {}
AUDIT: list[dict] = []
MAX_KEPT = 60
_lock = threading.Lock()

app = FastAPI(title="soc2-evidence-collector", version=__version__)


class Collect(BaseModel):
    run: str | None = None
    snapshot: str | None = Field(default=None, max_length=20000)


class Finding(BaseModel):
    check: str
    resource: str


class Approve(Finding):
    approver: str = Field(min_length=2, max_length=40)


class Intake(BaseModel):
    sender: str = Field(min_length=3, max_length=120)
    text: str = Field(min_length=10, max_length=1500)


class Tick(BaseModel):
    done: list[str] = Field(max_length=8)


def _keep(store: dict, key: str, value: dict) -> None:
    with _lock:
        store[key] = value
        while len(store) > MAX_KEPT:
            store.pop(next(iter(store)))


def _log(what: str) -> None:
    with _lock:
        previous = AUDIT[-1]["hash"] if AUDIT else ""
        entry = {"ts": int(time.time()), "what": what, "prev": previous}
        AUDIT.append(entry | {"hash": controls.digest(entry)})
        del AUDIT[:-200]


def _need(store: dict, key: str) -> dict:
    if key not in store:
        raise HTTPException(404, "unknown or expired id; collect or log the request again")
    return store[key]


def _view(rid: str, before: dict | None = None) -> dict:
    run = RUNS[rid]
    result = controls.evaluate(run["snapshot"])
    return {"id": rid, "drift": controls.drift(before, result), "snapshot": run["snapshot"], **result}


def _failing(rid: str, body: Finding) -> dict:
    for m in controls.evaluate(_need(RUNS, rid)["snapshot"])["matrix"]:
        if m["id"] == body.check:
            for r in m["results"]:
                if r["resource"] == body.resource and not r["ok"]:
                    return r
    raise HTTPException(404, "no failing result for that check and resource")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "checks": len(controls.CHECKS)}


@app.get("/api/state")
def state() -> dict:
    return {"gateway": bool(gateway.URL), "samples": intake.SAMPLES, "snapshot": baseline()}


@app.post("/api/collect")
def collect(body: Collect) -> dict:
    previous = RUNS.get(body.run or "")
    before = controls.evaluate(previous["snapshot"]) if previous else None
    if body.snapshot is not None:
        try:
            snapshot = json.loads(body.snapshot)
        except (json.JSONDecodeError, RecursionError) as e:
            raise HTTPException(422, f"not valid JSON: {e}") from e
        if not isinstance(snapshot, dict):
            raise HTTPException(422, "the snapshot must be a JSON object")
    else:
        snapshot = previous["snapshot"] if previous else baseline()
    rid = body.run if previous else uuid.uuid4().hex[:10]
    _keep(RUNS, rid, {"snapshot": snapshot})
    view = _view(rid, before)
    _log(f"collected {rid}: {view['passing']} passing, {view['failing']} failing")
    return view


@app.post("/api/run/{rid}/approve-fix")
def approve_fix(rid: str, body: Approve) -> dict:
    _failing(rid, body)
    snapshot = _need(RUNS, rid)["snapshot"]
    before = controls.evaluate(snapshot)
    try:
        controls.remediate(snapshot, body.check, body.resource)
    except (KeyError, StopIteration, TypeError) as e:
        raise HTTPException(409, "the pasted snapshot lacks the field this fix changes") from e
    _log(f"{body.approver} approved simulated fix {body.check} on {body.resource[:80]}")
    return _view(rid, before)


@app.get("/api/run/{rid}/evidence")
def evidence(rid: str) -> JSONResponse:
    _need(RUNS, rid)
    view = _view(rid)
    pack = {"period_as_of": view["as_of"], "snapshot_sha256": controls.digest(view["snapshot"]),
            "criteria": view["criteria"], "checks": view["matrix"]}
    return JSONResponse(pack | {"pack_sha256": controls.digest(pack)},
                        headers={"content-disposition": f'attachment; filename="evidence-{rid}.json"'})


def _visitor(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    return (forwarded.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _spawn(system: str, user: str, visitor: str, max_tokens: int, finish) -> str:
    job = uuid.uuid4().hex[:12]
    _keep(JOBS, job, {"state": "pending"})

    def work() -> None:
        try:
            g = gateway.chat(system, user, visitor, max_tokens=max_tokens)
            meta = {"tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
            if g["tier"] == "offline":
                result = {"ok": False, "note": "No language model was available (offline tier)."}
            else:
                result = finish(g["text"])
            result["model"] = meta
        except Exception as e:
            reason = str(e) if isinstance(e, RuntimeError) else type(e).__name__
            result = {"ok": False, "note": f"Model not used: {reason}."}
        JOBS[job] = {"state": "done", **result}

    threading.Thread(target=work, daemon=True).start()
    return job


@app.post("/api/run/{rid}/draft")
def draft_ticket(rid: str, body: Finding, request: Request) -> dict:
    row = _failing(rid, body)
    args = (body.check, row["resource"], row["observed"])

    def finish(text: str) -> dict:
        ok, why = draft.verify(text, *args)
        return {"ok": ok, "text": text, "check": why, "note": "" if ok else f"Draft rejected: {why}."}

    system, user = draft.prompt(*args)
    return {"template": draft.template(*args), "job": _spawn(system, user, _visitor(request), 90, finish)}


def _case_view(cid: str) -> dict:
    c = CASES[cid]
    return {"id": cid, "fields": c["fields"], "flags": c["flags"], "checklist": intake.checklist(c["fields"], c["flags"]),
            "done": sorted(c["done"]), "gate": intake.gate(c["fields"], c["flags"], c["done"])}


@app.post("/api/intake")
def log_request(body: Intake, request: Request) -> dict:
    fields = intake.read(body.text, body.sender)
    cid = uuid.uuid4().hex[:10]
    _keep(CASES, cid, {"fields": fields, "flags": intake.flags(body.text, fields), "done": set()})
    _log(f"request {cid} logged: {fields['type']} from {fields['sender'][:60]}")

    def finish(reply: str) -> dict:
        kept, rejected = intake.verify_reading(reply, body.text)
        differs = [k for k, v in kept.items() if v != fields[k]]
        return {"ok": bool(kept), "kept": kept, "rejected": rejected, "differs": differs,
                "note": "" if kept else "Nothing in the reply was usable."}

    return _case_view(cid) | {"job": _spawn(intake.PROMPT, body.text, _visitor(request), 110, finish)}


@app.post("/api/intake/{cid}/check")
def tick(cid: str, body: Tick) -> dict:
    case = _need(CASES, cid)
    allowed = {i["id"] for i in intake.checklist(case["fields"], case["flags"])}
    case["done"] = set(body.done) & allowed
    view = _case_view(cid)
    _log(f"request {cid}: {len(view['done'])} step(s) done, {'released' if view['gate']['release'] else 'held'}")
    return view


@app.get("/api/job/{job}")
def get_job(job: str) -> dict:
    return _need(JOBS, job)


@app.get("/api/eval")
def eval_report() -> dict:
    return evals.run()


@app.get("/api/audit")
def audit() -> list[dict]:
    return AUDIT[-40:][::-1]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
