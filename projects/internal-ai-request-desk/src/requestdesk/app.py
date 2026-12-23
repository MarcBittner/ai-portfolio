import copy
import os
import threading
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent as ag
from . import model
from .data import AGENTS, CONTROLS, REQUESTS

WEB = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parents[2] / "web"))
READY_POINTS = {"yes": 25, "partly": 12, "no": 0}
lock = threading.Lock()
state: dict = {}


def reset() -> None:
    state.clear()
    state["requests"] = copy.deepcopy(REQUESTS)
    state["work"] = {}


reset()
app = FastAPI(title="Internal AI request desk")


def work(rid: str) -> dict:
    return state["work"].setdefault(rid, {"controls": [], "tests": None, "release": None})


def score(r: dict) -> dict:
    parts = {
        "Time saved (hours a week, up to 30)": round(min(r["hours"], 30) * 2),
        "Data ready": READY_POINTS[r["data_ready"]],
        "Regulated or personal data": -10 * r["gxp"] - 5 * r["personal"],
        "Reuses a built pattern": 15 if r["id"] in AGENTS else 0,
    }
    return {"total": sum(parts.values()), "parts": parts}


def view(r: dict) -> dict:
    w = work(r["id"])
    stage = ("Released" if w["release"] else "Testing" if w["tests"] else
             "Prototype" if r["id"] in AGENTS else
             "Needs data" if r["data_ready"] == "no" else "To build")
    return {**r, "score": score(r), "stage": stage}


def find(rid: str) -> dict:
    for r in state["requests"]:
        if r["id"] == rid:
            return r
    raise HTTPException(404, "No such request")


def built(rid: str) -> dict:
    find(rid)
    if rid not in AGENTS:
        raise HTTPException(409, "No prototype has been built for this request yet")
    return AGENTS[rid]


class NewRequest(BaseModel):
    team: str = Field(min_length=2, max_length=40)
    title: str = Field(min_length=5, max_length=90)
    hours: int = Field(ge=1, le=200)
    data_ready: str = Field(pattern="^(yes|partly|no)$")
    gxp: bool = False
    personal: bool = False


class Controls(BaseModel):
    controls: list[str] = []


class Ask(Controls):
    question: str = Field(min_length=3, max_length=300)


class Release(BaseModel):
    owner: str = Field(default="", max_length=60)
    reviewer: str = Field(default="", max_length=60)


def known(names: list[str]) -> set[str]:
    return {n for n in names if n in CONTROLS}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/requests")
def list_requests() -> dict:
    ranked = sorted((view(r) for r in state["requests"]), key=lambda r: -r["score"]["total"])
    return {"requests": ranked, "model": model.configured()}


@app.post("/api/requests", status_code=201)
def add_request(new: NewRequest) -> dict:
    with lock:
        if len(state["requests"]) >= 20:
            raise HTTPException(409, "The queue is full. Press Reset sample data.")
        r = {"id": f"REQ-{len(state['requests']) + 1}", "ask": new.title, "people": None,
             "sources": ["Not yet identified"], **new.model_dump()}
        state["requests"].append(r)
    return view(r)


@app.get("/api/requests/{rid}")
def detail(rid: str) -> dict:
    r = find(rid)
    spec = AGENTS.get(rid)
    out = {"request": view(r), **work(rid), "control_names": CONTROLS, "agent": None}
    if spec:
        out["agent"] = {"pattern": spec["pattern"], "table": spec["table"], "rows": spec["rows"],
                        "documents": spec["documents"], "questions": [c["q"] for c in spec["cases"]]}
    return out


@app.post("/api/requests/{rid}/ask")
def ask(rid: str, body: Ask, x_visitor_id: str = Header(default="")) -> dict:
    spec = built(rid)
    chat = (lambda s, p: model.chat(s, p, x_visitor_id[:64])) if model.configured() else None
    return ag.run(spec, body.question, known(body.controls), chat)


@app.post("/api/requests/{rid}/test")
def test(rid: str, body: Controls) -> dict:
    spec = built(rid)
    controls = known(body.controls)
    results = []
    for case in spec["cases"]:
        got = ag.run(spec, case["q"], controls)
        passed, expected = ag.grade(case, got)
        results.append({"question": case["q"], "kind": case["kind"], "expected": expected, "passed": passed,
                        "answer": got["answer"], "cites": got["cites"]})
    with lock:
        w = work(rid)
        w.update(controls=sorted(controls), tests=results, release=None)
    return {"tests": results, "passed": sum(t["passed"] for t in results), "total": len(results)}


def blockers(r: dict, w: dict, body: Release) -> list[str]:
    out = []
    if not w["tests"]:
        return ["Run the test cases first."]
    failed = [t for t in w["tests"] if not t["passed"]]
    if failed:
        out.append(f"{len(failed)} of {len(w['tests'])} test cases fail.")
    need = ["current_only", "refuse_uncovered"] + (["no_decisions"] if r["gxp"] else [])
    out += [f"Turn on: {CONTROLS[c]}." for c in need if c not in w["controls"]]
    if not body.owner.strip():
        out.append("Name the business owner.")
    if r["gxp"] and not body.reviewer.strip():
        out.append("Regulated work: name the quality reviewer.")
    return out


def playbook(r: dict, w: dict, body: Release) -> str:
    spec = AGENTS[r["id"]]
    lines = [
        f"# {r['id']} {r['title']}", "",
        f"Team: {r['team']}. Business owner: {body.owner.strip()}."
        + (f" Quality reviewer: {body.reviewer.strip()}." if r["gxp"] else ""),
        "", "## Problem", r["ask"], "", "## Pattern", spec["pattern"], "",
        "## Data", *[f"- {s}" for s in r["sources"]], "",
        "## Controls", *[f"- {CONTROLS[c]}" for c in w["controls"]], "",
        "## Evidence", f"{len(w['tests'])} of {len(w['tests'])} test cases pass.", "",
        "## Still open before real use",
        "- Connect real data with per-user access rights.",
        "- Log every question, source and answer.",
        "- Re-run the test cases when a document or the model changes.",
    ]
    if r["gxp"]:
        lines.append("- Complete computer system validation.")
    return "\n".join(lines)


@app.post("/api/requests/{rid}/release")
def release(rid: str, body: Release) -> dict:
    built(rid)
    r = find(rid)
    with lock:
        w = work(rid)
        why = blockers(r, w, body)
        w["release"] = None if why else playbook(r, w, body)
    return {"released": not why, "blockers": why, "playbook": w["release"]}


@app.post("/api/reset")
def reset_all() -> dict:
    with lock:
        reset()
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB), name="static")
