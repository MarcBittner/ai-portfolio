import copy
import json
import secrets
import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from . import claims_system as cs
from .documents import INBOX, PLAN
from .guide import REQUIREMENTS, guide
from .reader import FIELDS, LABELS, VERSIONS, ModelUnavailable, checks, iso_date, read_model, read_rules

GATE = 95.0
MAX_VISITORS = 300
MAX_TEXT = 3000
DIST = Path(__file__).resolve().parents[2] / "web" / "dist"

app = FastAPI(title="Payer document AI go-live desk")
_sessions: OrderedDict[str, dict] = OrderedDict()
_lock = threading.Lock()


def new_state() -> dict:
    return {"version": "v1", "mapping": dict(cs.DEFAULT_MAPPING), "received": {}, "deliveries": [], "log": [],
            "docs": {d["id"]: {**copy.deepcopy(d), "fields": read_rules(d["text"], "v1"), "reader": "rules v1",
                               "overrides": {}, "status": "to review", "auth_id": None} for d in INBOX}}


@app.middleware("http")
async def session(request: Request, call_next):
    sid = request.cookies.get("sid", "")
    if not (8 <= len(sid) <= 64):
        sid = secrets.token_urlsafe(18)
    request.state.sid = sid
    response = await call_next(request)
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "private, no-store"
    response.set_cookie("sid", sid, httponly=True, samesite="lax", max_age=86400)
    return response


def state_of(request: Request) -> dict:
    with _lock:
        sid = request.state.sid
        if sid not in _sessions:
            _sessions[sid] = new_state()
            while len(_sessions) > MAX_VISITORS:
                _sessions.popitem(last=False)
        _sessions.move_to_end(sid)
        return _sessions[sid]


def doc_of(state: dict, doc_id: str) -> dict:
    if doc_id not in state["docs"]:
        raise HTTPException(404, "No such document")
    return state["docs"][doc_id]


def log(state: dict, text: str) -> None:
    state["log"] = [text, *state["log"]][:50]


def score(version: str, state: dict) -> dict:
    """Accuracy of a rules version on the plan's known answers, including reviewer corrections."""
    per_field = {f: 0 for f in FIELDS}
    misses = []
    for d in state["docs"].values():
        truth = {**d["truth"], **{k: v["value"] for k, v in d["overrides"].items()}}
        got = read_rules(d["text"], version)
        for f in FIELDS:
            if got[f]["value"] == truth[f]:
                per_field[f] += 1
            else:
                misses.append({"doc": d["id"], "field": LABELS[f], "read": got[f]["value"], "expected": truth[f]})
    n = len(state["docs"])
    return {"version": version, "note": VERSIONS[version]["note"], "documents": n,
            "accuracy": round(100 * sum(per_field.values()) / (n * len(FIELDS)), 1),
            "fields": {LABELS[f]: round(100 * c / n, 1) for f, c in per_field.items()}, "misses": misses}


def release_block(candidate: dict, current: dict) -> list[str]:
    reasons = []
    if candidate["accuracy"] < GATE:
        reasons.append(f"Accuracy {candidate['accuracy']}% is under the {GATE:.0f}% go-live bar")
    worse = [f for f, v in candidate["fields"].items() if v < current["fields"][f]]
    if worse:
        reasons.append("Worse than the rules in use on: " + ", ".join(worse))
    return reasons


def public_doc(d: dict) -> dict:
    return {"id": d["id"], "kind": d["kind"], "text": d["text"], "fields": d["fields"], "reader": d["reader"],
            "overrides": d["overrides"], "status": d["status"], "auth_id": d["auth_id"],
            "problems": checks(d["fields"])}


def view(state: dict) -> dict:
    accuracy = score(state["version"], state)["accuracy"]
    docs = [public_doc(d) for d in state["docs"].values()]
    failed = [d for d in docs if d["status"] == "send failed"]
    posted = [d for d in docs if d["status"] in ("sent", "approved by claims system")]
    held = [d for d in docs if d["status"] == "to review" and d["problems"]]
    gate = [
        {"label": "Reading accuracy on your test set", "ok": accuracy >= GATE,
         "detail": f"{accuracy}% with rules {state['version']}, bar {GATE:.0f}%", "tab": "tests"},
        {"label": "Claims system accepts our requests", "ok": bool(posted) and not failed,
         "detail": f"{len(posted)} accepted, {len(failed)} rejected", "tab": "integration"},
        {"label": "No request waiting on a failed check", "ok": not held,
         "detail": f"{len(held)} held for a reviewer", "tab": "review"},
    ]
    return {"plan": PLAN, "gate": gate, "ready": all(g["ok"] for g in gate), "docs": docs,
            "version": state["version"], "mapping": state["mapping"], "choices": cs.MAPPING_CHOICES,
            "deliveries": state["deliveries"], "log": state["log"], "labels": LABELS,
            "requirements": [{"need": n, "met": m, "answer": a} for n, m, a in REQUIREMENTS]}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def get_state(request: Request):
    return view(state_of(request))


@app.post("/api/reset")
def reset(request: Request):
    state = state_of(request)
    state.clear()
    state.update(new_state())
    return view(state)


@app.post("/api/docs/{doc_id}/read")
def read(doc_id: str, request: Request, payload: dict = Body(...)):
    state = state_of(request)
    d = doc_of(state, doc_id)
    if d["status"] != "to review":
        raise HTTPException(409, "This document has already been approved")
    if payload.get("with") == "model":
        try:
            d["fields"], d["reader"] = read_model(d["text"], request.state.sid)
        except ModelUnavailable as err:
            raise HTTPException(424, f"{err} The rules reading is unchanged.") from err
    else:
        d["fields"], d["reader"] = read_rules(d["text"], state["version"]), f"rules {state['version']}"
    d["overrides"] = {}
    log(state, f"{doc_id}: read again by {d['reader']}")
    return view(state)


@app.post("/api/try")
def try_text(request: Request, payload: dict = Body(...)):
    """Pre-sales: read a prospect's own sample. Nothing is stored."""
    text = str(payload.get("text", ""))[:MAX_TEXT]
    if payload.get("with") == "model":
        try:
            fields, reader = read_model(text, request.state.sid)
        except ModelUnavailable as err:
            raise HTTPException(424, str(err)) from err
    else:
        version = state_of(request)["version"]
        fields, reader = read_rules(text, version), f"rules {version}"
    return {"fields": fields, "reader": reader, "problems": checks(fields)}


@app.post("/api/docs/{doc_id}/override")
def override(doc_id: str, request: Request, payload: dict = Body(...)):
    state = state_of(request)
    d = doc_of(state, doc_id)
    field = payload.get("field")
    value = str(payload.get("value", "")).strip()[:80]
    reason = str(payload.get("reason", "")).strip()[:200]
    if field not in FIELDS or not value or not reason:
        raise HTTPException(422, "Give the field, the right value and a reason")
    if field in ("dob", "service_date"):
        value = iso_date(value)
        if not value:
            raise HTTPException(422, "Write the date as YYYY-MM-DD or MM/DD/YYYY")
    if d["status"] not in ("to review", "send failed"):
        raise HTTPException(409, "This document has already been sent")
    d["overrides"][field] = {"value": value, "was": d["fields"][field]["value"], "reason": reason}
    d["fields"][field] = {"value": value, "quote": ""}
    log(state, f"{doc_id}: reviewer set {LABELS[field]} to {value} ({reason})")
    return view(state)


@app.post("/api/docs/{doc_id}/send")
def send(doc_id: str, request: Request):
    """Reviewer approval. Also used to retry after a mapping fix."""
    state = state_of(request)
    d = doc_of(state, doc_id)
    problems = checks(d["fields"])
    if problems:
        raise HTTPException(409, "Fix first: " + "; ".join(problems))
    values = {f: d["fields"][f]["value"] for f in FIELDS}
    body = cs.build_payload(values, state["mapping"])
    code, reply = cs.receive(body, f"{doc_id}-v1", state["received"])
    state["deliveries"] = [{"doc": doc_id, "code": code, "request": body, "reply": reply},
                           *state["deliveries"]][:30]
    if code == 201:
        d["status"], d["auth_id"] = "sent", reply["authorizationId"]
    elif code == 422:
        d["status"] = "send failed"
    log(state, f"{doc_id}: approved and sent, claims system answered {code}")
    return view(state)


@app.put("/api/mapping")
def set_mapping(request: Request, payload: dict = Body(...)):
    state = state_of(request)
    for key, value in payload.items():
        if key not in cs.MAPPING_CHOICES or value not in cs.MAPPING_CHOICES[key]:
            raise HTTPException(422, "Unknown mapping setting")
        state["mapping"][key] = value
    log(state, "Field mapping changed")
    return view(state)


@app.post("/api/webhooks/claims-status")
async def claims_status(request: Request):
    body = await request.body()
    if not cs.verify(body, request.headers.get("x-signature", "")):
        raise HTTPException(401, "Signature does not match")
    return {"accepted": True}


@app.post("/api/simulate-webhook")
def simulate_webhook(request: Request, payload: dict = Body(...)):
    """The stand-in claims system calls back. `forged` signs with the wrong secret."""
    state = state_of(request)
    sent = [d for d in state["docs"].values() if d["status"] == "sent"]
    if not sent:
        raise HTTPException(409, "Send a request first")
    d = sent[0]
    body, signature = cs.status_webhook(d["auth_id"], "wrong-secret" if payload.get("forged") else cs.WEBHOOK_SECRET)
    ok = cs.verify(body, signature)
    if ok:
        d["status"] = json.loads(body)["status"] + " by claims system"
    state["deliveries"] = [{"doc": d["id"], "code": 200 if ok else 401, "request": json.loads(body),
                            "reply": {"webhook": "accepted" if ok else "rejected, bad signature"}},
                           *state["deliveries"]][:30]
    log(state, f"{d['id']}: status webhook {'accepted' if ok else 'rejected, bad signature'}")
    return view(state)


@app.get("/api/tests/{version}")
def run_tests(version: str, request: Request):
    if version not in VERSIONS:
        raise HTTPException(404, "No such version")
    state = state_of(request)
    current = score(state["version"], state)
    candidate = score(version, state)
    return {"current": current, "candidate": candidate, "blocked": release_block(candidate, current)}


@app.post("/api/release/{version}")
def release(version: str, request: Request):
    result = run_tests(version, request)
    state = state_of(request)
    if result["blocked"]:
        return JSONResponse({"detail": "Release blocked: " + "; ".join(result["blocked"])}, status_code=409)
    state["version"] = version
    for d in state["docs"].values():
        if d["status"] == "to review" and not d["overrides"]:
            d["fields"], d["reader"] = read_rules(d["text"], version), f"rules {version}"
    log(state, f"Reading rules {version} released")
    return view(state)


@app.get("/api/guide")
def get_guide(request: Request):
    state = state_of(request)
    return PlainTextResponse(guide(state["mapping"], state["version"]),
                             headers={"Content-Disposition": 'attachment; filename="integration-guide.md"'})


if DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/")
    def index():
        return FileResponse(DIST / "index.html")
