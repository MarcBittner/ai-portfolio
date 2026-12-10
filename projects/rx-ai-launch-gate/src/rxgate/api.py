from __future__ import annotations

from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import gate, llm
from .audit import Audit
from .pods import CLAUSES, GUARDS, PODS, TOOL_POLICY

app = FastAPI(title="rx-ai-launch-gate")
SESSIONS: OrderedDict[str, dict] = OrderedDict()
MAX_SESSIONS = 200


class Release(BaseModel):
    session: str = Field(max_length=64)
    pod: str
    clauses: list[str]
    guards: list[str]
    tools: list[str]


class SignOff(BaseModel):
    session: str = Field(max_length=64)
    pod: str
    role: str
    name: str = Field(max_length=60)


class Question(BaseModel):
    session: str = Field(max_length=64)
    text: str = Field(min_length=1, max_length=400)


def session(sid: str) -> dict:
    if sid not in SESSIONS:
        SESSIONS[sid] = {"runs": {}, "signed": {}, "audit": Audit()}
        if len(SESSIONS) > MAX_SESSIONS:
            SESSIONS.popitem(last=False)
    return SESSIONS[sid]


def pod_or_404(pod: str) -> dict:
    if pod not in PODS:
        raise HTTPException(404, "unknown pod")
    return PODS[pod]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/board")
def board():
    pods = [
        {"id": k, **{f: v[f] for f in ("name", "owner", "what", "tier", "change", "candidate", "production")}}
        | {"verdict": gate.evaluate(k, v["candidate"])["verdict"]}
        for k, v in PODS.items()
    ]
    return {"pods": pods, "clauses": CLAUSES, "guards": GUARDS, "tools": list(TOOL_POLICY)}


@app.post("/api/gate")
def run_gate(r: Release):
    pod = pod_or_404(r.pod)
    if set(r.clauses) - set(CLAUSES) or set(r.guards) - set(GUARDS) or set(r.tools) - set(TOOL_POLICY):
        raise HTTPException(422, "unknown clause, guardrail or tool")
    rel = pod["candidate"] | {"clauses": sorted(r.clauses), "guards": sorted(r.guards), "tools": sorted(r.tools)}
    report = gate.evaluate(r.pod, rel)
    s = session(r.session)
    s["runs"][r.pod] = report
    s["signed"][r.pod] = {}
    s["audit"].add("gate", report["verdict"], f"{r.pod} {report['version']}")
    return report


@app.post("/api/signoff")
def sign_off(a: SignOff):
    pod_or_404(a.pod)
    s = session(a.session)
    report = s["runs"].get(a.pod)
    if not report:
        raise HTTPException(409, "run the gate first")
    if report["verdict"] == "BLOCKED":
        raise HTTPException(409, "a blocked release cannot be signed off")
    if a.role not in report["approvers"] or not a.name.strip():
        raise HTTPException(422, "a name and one of the required roles are needed")
    signed = s["signed"][a.pod]
    if a.name.strip().lower() in (n.lower() for r, n in signed.items() if r != a.role):
        raise HTTPException(409, "the two sign-offs must be different people")
    signed[a.role] = a.name.strip()
    s["audit"].add(a.name.strip(), f"signed as {a.role}", f"{a.pod} {report['version']}")
    waiting = [r for r in report["approvers"] if r not in signed]
    if not waiting:
        s["audit"].add("gate", "SHIPPED", f"{a.pod} {report['version']}")
    return {"shipped": not waiting, "waiting_for": waiting}


@app.get("/api/audit")
def audit(session_id: str):
    a = session(session_id[:64])["audit"]
    return {"entries": a.entries, "intact": a.verify()}


@app.post("/api/ask")
def ask(q: Question):
    return llm.ask(q.text, visitor=q.session)
