import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import ai, data, rules

app = FastAPI(title="GTM capability roadmap board")
WEB = Path(__file__).parent / "web"
lock = threading.Lock()


def fresh() -> dict:
    return {"capacity": 34, "requests": data.requests(), "pins": {}, "reasons": {}, "specs": {}, "moved": []}


state = fresh()


def find(rid: str) -> dict:
    for r in state["requests"]:
        if r["id"] == rid:
            return r
    raise HTTPException(404, "No such request")


def rows() -> list[dict]:
    return rules.roadmap(state["requests"], state["capacity"], state["pins"])


def board() -> dict:
    ranked = rows()
    specs = {}
    for rid, spec in state["specs"].items():
        r = find(rid)
        specs[rid] = {**spec, "blockers": rules.release_blockers(spec, r["sox"], r["team"])}
    stages = [{"stage": s, "system": system,
               "open": sum(1 for r in ranked if r["stage"] == s and not specs.get(r["id"], {}).get("released")),
               "deferred": sum(1 for r in ranked if r["stage"] == s and r["quarter"] == "Deferred"),
               "sox": any(r["stage"] == s and r["sox"] for r in ranked)} for s, system in data.STAGES]
    return {"capacity": state["capacity"], "used": rules.used(ranked), "rows": ranked, "stages": stages,
            "specs": specs, "moved": state["moved"]}


def change(fn) -> dict:
    with lock:
        before = rows()
        fn()
        state["moved"] = rules.moved(before, rows())
        return board()


class Capacity(BaseModel):
    points: int = Field(ge=13, le=80)


class Pin(BaseModel):
    quarter: Literal["Q1", "Q2", "Q3", "Deferred", ""]
    reason: str = Field("", max_length=200)


class Approval(BaseModel):
    criteria: list[str] = Field(min_length=1, max_length=8)


class Uat(BaseModel):
    tester: str = Field("", max_length=40)
    results: list[Literal["pass", "fail", ""]] = Field(max_length=8)
    trained: bool = False


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/board")
def get_board():
    with lock:
        return board()


@app.post("/api/reset")
def reset():
    with lock:
        state.clear()
        state.update(fresh())
        return board()


@app.post("/api/capacity")
def capacity(body: Capacity):
    return change(lambda: state.update(capacity=body.points))


@app.post("/api/requests/{rid}/pin")
def pin(rid: str, body: Pin):
    find(rid)
    if body.quarter and not body.reason.strip():
        raise HTTPException(422, "Give the reason for overriding the score")

    def apply():
        if body.quarter:
            state["pins"][rid] = body.quarter
            state["reasons"][rid] = body.reason.strip()
        else:
            state["pins"].pop(rid, None)
            state["reasons"].pop(rid, None)

    return change(apply)


@app.post("/api/requests/{rid}/draft")
def draft(rid: str):
    with lock:
        r = dict(find(rid))
    spec = {**ai.draft(r), "approved": False, "results": [], "tester": "", "trained": False, "released": False}
    with lock:
        state["specs"][rid] = spec
        return board()


def spec_of(rid: str) -> dict:
    find(rid)
    if rid not in state["specs"]:
        raise HTTPException(409, "Draft the requirements first")
    return state["specs"][rid]


@app.post("/api/requests/{rid}/approve")
def approve(rid: str, body: Approval):
    criteria = [c.strip() for c in body.criteria if c.strip()]
    if len(ai.criteria_in("\n".join(criteria))) != len(body.criteria):
        raise HTTPException(422, "Each criterion must read Given ..., when ..., then ...")
    with lock:
        spec_of(rid).update(criteria=criteria, approved=True, results=[""] * len(criteria), released=False)
        return board()


@app.post("/api/requests/{rid}/uat")
def uat(rid: str, body: Uat):
    with lock:
        spec = spec_of(rid)
        if not spec["approved"]:
            raise HTTPException(409, "Approve the acceptance criteria before testing")
        if len(body.results) != len(spec["criteria"]):
            raise HTTPException(422, "One result per criterion")
        spec.update(tester=body.tester, results=body.results, trained=body.trained, released=False)
        return board()


@app.post("/api/requests/{rid}/release")
def release(rid: str):
    with lock:
        spec = spec_of(rid)
        r = find(rid)
        blockers = rules.release_blockers(spec, r["sox"], r["team"])
        if blockers:
            raise HTTPException(409, "; ".join(blockers))
        spec["released"] = True
        return board()


@app.get("/api/brief", response_class=PlainTextResponse)
def brief():
    with lock:
        return rules.brief(rows(), state["capacity"], state["reasons"])
