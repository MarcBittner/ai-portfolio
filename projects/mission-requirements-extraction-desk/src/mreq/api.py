"""FastAPI service: extraction, review, sizing and the one-page UI. State is in memory."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from mreq import __version__, evaluate, llm, model
from mreq.data import MISSIONS
from mreq.design import size
from mreq.extract import FIELDS, extract

STATIC = Path(__file__).parent / "static"
BY_ID = {m["id"]: m for m in MISSIONS}
app = FastAPI(title="Mission requirements desk", version=__version__)
_runs: dict[str, dict] = {}
_audit: list[dict] = []
_count = 0


class Doc(BaseModel):
    id: str = Field(max_length=40)
    title: str = Field(default="", max_length=120)
    text: str = Field(max_length=4000)


class ExtractReq(BaseModel):
    mission: str
    docs: list[Doc] | None = Field(default=None, max_length=6)


class Answer(BaseModel):
    field: str
    value: float = Field(gt=0, le=100000, allow_inf_nan=False)
    note: str = Field(min_length=3, max_length=200)


def _run(rid: str) -> dict:
    if rid not in _runs:
        raise HTTPException(404, "unknown run; extract again")
    return _runs[rid]


def _view(run: dict) -> dict:
    fields = list(run["fields"].values())
    open_fields = [f for f in fields if f["value"] is None]
    return {"id": run["id"], "mission": run["mission"], "fields": fields, "open": len(open_fields),
            "questions": [{"field": f["key"], "label": f["label"], "ask": FIELDS[f["key"]][5], "why": f["why"]} for f in open_fields],
            "design": None if open_fields else size({f["key"]: f["value"] for f in fields}),
            "approved": run["approved"]}


def _log(run: dict, what: str) -> None:
    _audit.append({"at": time.strftime("%H:%M:%S", time.gmtime()), "run": run["id"], "mission": run["mission"], "what": what})
    del _audit[:-100]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "missions": len(MISSIONS), "gateway": llm.configured()}


@app.get("/api/missions")
def missions() -> list[dict]:
    return MISSIONS


@app.post("/api/extract")
def do_extract(req: ExtractReq) -> dict:
    global _count
    if req.mission not in BY_ID:
        raise HTTPException(404, "unknown mission")
    docs = [d.model_dump() for d in req.docs] if req.docs else BY_ID[req.mission]["docs"]
    _count += 1
    run = {"id": f"r{_count}", "mission": req.mission, "docs": docs, "fields": extract(docs), "approved": False}
    _runs[run["id"]] = run
    if len(_runs) > 200:
        _runs.pop(next(iter(_runs)))
    return _view(run)


@app.post("/api/runs/{rid}/answer")
def answer(rid: str, a: Answer) -> dict:
    run = _run(rid)
    f = run["fields"].get(a.field)
    if not f:
        raise HTTPException(404, "unknown field")
    if f["status"] == "confirmed":
        raise HTTPException(409, "that field is already confirmed by the documents")
    if run["approved"]:
        raise HTTPException(409, "already approved")
    f.update(value=a.value, status="reviewed", why=f"engineer: {a.note}")
    _log(run, f"{f['label']} set to {a.value:g} {f['unit']} ({a.note})")
    return _view(run)


@app.post("/api/runs/{rid}/approve")
def approve(rid: str) -> dict:
    run = _run(rid)
    view = _view(run)
    if not view["design"] or not view["design"]["chosen"]:
        raise HTTPException(409, "nothing to approve: fields are open or no bus fits")
    if run["approved"]:
        raise HTTPException(409, "already approved")
    run["approved"] = True
    _log(run, f"baseline approved on the {view['design']['chosen']} bus (simulated)")
    return _view(run)


@app.post("/api/runs/{rid}/model")
def ask_model(rid: str, request: Request) -> dict:
    run = _run(rid)
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return model.run(run["docs"], extract(run["docs"]), visitor)


@app.get("/api/bad-proposals")
def bad_list() -> list[dict]:
    return evaluate.BAD_PROPOSALS


@app.post("/api/bad-proposals/{bid}")
def bad_try(bid: str) -> dict:
    bad = next((b for b in evaluate.BAD_PROPOSALS if b["id"] == bid), None)
    if not bad:
        raise HTTPException(404, "unknown proposal")
    return evaluate.try_bad(bad)


@app.get("/api/audit")
def audit() -> list[dict]:
    return _audit[-30:]


@app.get("/api/eval")
def get_eval() -> dict:
    return evaluate.run()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
