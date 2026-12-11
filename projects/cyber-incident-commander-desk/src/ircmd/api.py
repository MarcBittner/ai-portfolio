import copy
import threading
import uuid
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ircmd import __version__, ai, engine, evaluate, gateway
from ircmd.data import ROLES, SCENARIOS, TOOLS

STATIC = Path(__file__).parent / "static"
CASES: "OrderedDict[str, dict]" = OrderedDict()
MAX_CASES = 500
_lock = threading.Lock()

app = FastAPI(title="cyber-incident-commander-desk", version=__version__)


class Start(BaseModel):
    scenario: str = Field(max_length=40)


class Step(BaseModel):
    use_model: bool = True


class Decision(BaseModel):
    action: str = Field(max_length=40)
    role: str = Field(max_length=40)
    approve: bool = True


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _case(cid: str) -> dict:
    case = CASES.get(cid)
    if not case:
        raise HTTPException(404, "case expired; open the scenario again")
    return case


def _view(cid: str, case: dict) -> dict:
    return {"id": cid, "scenario": case["scenario"], "evidence": case["evidence"], "audit": case["audit"],
            "assessment": engine.assess(case), "timeline": engine.timeline(case), "proposals": engine.proposals(case),
            "remaining": engine.remaining(case)}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "scenarios": len(SCENARIOS)}


@app.get("/api/state")
def state() -> dict:
    return {"gateway": bool(gateway.URL), "tools": TOOLS, "roles": {k: v for k, v in ROLES.items()},
            "scenarios": [{"id": k, "title": v["title"], "region": v["region"], "alert": v["alert"]} for k, v in SCENARIOS.items()]}


@app.post("/api/case")
def open_case(body: Start) -> dict:
    try:
        case = engine.new_case(body.scenario)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    cid = uuid.uuid4().hex[:12]
    with _lock:
        CASES[cid] = case
        while len(CASES) > MAX_CASES:
            CASES.popitem(last=False)
    return _view(cid, case)


@app.post("/api/case/{cid}/step")
def step(cid: str, body: Step, request: Request) -> dict:
    case = _case(cid)
    try:
        pick = ai.next_tool(case, _visitor(request), body.use_model)
        with _lock:
            engine.collect(case, pick["tool"], pick["chosen_by"])
    except ValueError as e:
        raise HTTPException(409, str(e)) from e
    return _view(cid, case) | {"pick": pick}


@app.post("/api/case/{cid}/run")
def run_all(cid: str) -> dict:
    case = _case(cid)
    with _lock:
        for tool in engine.remaining(case):
            engine.collect(case, tool, "playbook")
    return _view(cid, case)


@app.post("/api/case/{cid}/decide")
def decide(cid: str, body: Decision) -> dict:
    case = _case(cid)
    with _lock:
        result = engine.decide(case, body.action, body.role, body.approve)
    return _view(cid, case) | {"result": result}


@app.post("/api/case/{cid}/tamper")
def tamper(cid: str) -> dict:
    """Edits a copy of the record to show the chain catching it; the real case is untouched."""
    evidence = copy.deepcopy(_case(cid)["evidence"])
    if not evidence:
        raise HTTPException(409, "collect evidence first")
    target = evidence[len(evidence) // 2]
    target["text"] += " (quietly edited)"
    return {"edited": target["id"], "chain_broken_at": engine.verify_chain(evidence)}


@app.post("/api/case/{cid}/postmortem")
def postmortem(cid: str, request: Request) -> dict:
    case = _case(cid)
    if not case["evidence"]:
        raise HTTPException(409, "collect evidence first")
    s = ai.summary(case, _visitor(request))
    return s | {"markdown": ai.postmortem(case, s["summary"])}


@app.get("/api/board")
def board() -> dict:
    return engine.board()


@app.post("/api/board/note")
def board_note(request: Request) -> dict:
    return ai.board_note(_visitor(request))


@app.get("/api/eval")
def eval_report() -> dict:
    return evaluate.run()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
