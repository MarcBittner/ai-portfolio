"""FastAPI service: the versioned status API other teams call, plus the one-page UI. State is in memory."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from gate import __version__, domain, engine, evaluate, llm
from gate.domain import BAD_PROPOSALS, CASES, Rejected

STATIC = Path(__file__).parent / "static"
BY_ID = {c["id"]: c for c in CASES}
BY_REF = {c["record"]["ref"]: c for c in CASES}
app = FastAPI(title=domain.NAME, version=__version__)
_audit: list[dict] = []
_runs: dict[str, dict] = {}
_eval: dict = {}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _case(cid: str) -> dict:
    if cid not in BY_ID:
        raise HTTPException(404, f"unknown case {cid!r}")
    return BY_ID[cid]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "cases": len(CASES),
            "gateway": llm.configured()}


def _application(ref: str) -> dict:
    if ref not in BY_REF:
        raise HTTPException(404, f"unknown application {ref!r}")
    return BY_REF[ref]


@app.get("/v1/applications/{ref}/status")
def status(ref: str) -> dict:
    case = _application(ref)
    return {"ref": ref, "record": case["record"], "needs_caseworker": case["id"] in domain.ABSTAIN}


@app.get("/v1/applications/{ref}/explanation")
def explanation(ref: str, request: Request, model: bool = False) -> dict:
    case = _application(ref)
    out = engine.run(case, model, _visitor(request))
    if not out["chosen"]:
        return {"ref": ref, "message": None, "needs_caseworker": True, "reason": out["deterministic"]["reason"]}
    entry = out[out["chosen"]]
    return {"ref": ref, "message": entry["proposal"]["message"], "needs_caseworker": False, "written_by": out["chosen"],
            "reading_grade": entry["result"]["grade"], "checks": entry["result"]["checks"],
            "note": (out["model"] or {}).get("label", "")}


class CheckReq(BaseModel):
    message: str = Field(max_length=2000)


@app.post("/v1/applications/{ref}/check")
def check_message(ref: str, req: CheckReq) -> dict:
    case = _application(ref)
    if case["id"] in domain.ABSTAIN:
        return {"ref": ref, "ok": False, "reading_grade": None, "checks": [], "reason": domain.ABSTAIN[case["id"]]}
    checks = domain.results(case, req.message)
    return {"ref": ref, "ok": all(c["ok"] for c in checks), "reading_grade": domain.grade(req.message), "checks": checks, "reason": ""}


@app.get("/api/meta")
def meta() -> dict:
    return {"name": domain.NAME, "title": domain.TITLE, "tagline": domain.TAGLINE,
            "input_label": domain.INPUT_LABEL, "plan_label": domain.PLAN_LABEL,
            "approve_label": domain.APPROVE_LABEL}


@app.get("/api/cases")
def cases() -> list[dict]:
    return [{**{k: c[k] for k in ("id", "title", "blurb", "body", "guided")}, "ref": c["record"]["ref"]} for c in CASES]


class RunReq(BaseModel):
    case: str
    use_model: bool = False


@app.post("/api/run")
def run(req: RunReq, request: Request) -> dict:
    out = engine.run(_case(req.case), req.use_model, _visitor(request))
    out["id"] = f"r{len(_runs) + 1}"
    out["decision"] = None
    _runs[out["id"]] = out
    if len(_runs) > 200:
        _runs.pop(next(iter(_runs)))
    return out


@app.get("/api/bad-proposals")
def bad_proposals() -> list[dict]:
    return [{k: b[k] for k in ("id", "case", "title", "proposal")} for b in BAD_PROPOSALS]


class BadReq(BaseModel):
    id: str


@app.post("/api/bad-proposals")
def try_bad(req: BadReq) -> dict:
    bad = next((b for b in BAD_PROPOSALS if b["id"] == req.id), None)
    if not bad:
        raise HTTPException(404, "unknown proposal")
    try:
        engine.check(BY_ID[bad["case"]], bad["proposal"])
    except Rejected as exc:
        return {"id": bad["id"], "title": bad["title"], "accepted": False, "reason": str(exc)}
    return {"id": bad["id"], "title": bad["title"], "accepted": True, "reason": ""}


class Decision(BaseModel):
    run: str
    approve: bool


@app.post("/api/decide")
def decide(d: Decision) -> dict:
    run = _runs.get(d.run)
    if not run or not run["chosen"]:
        raise HTTPException(404, "unknown run or nothing to approve")
    if run["decision"]:
        raise HTTPException(409, "already decided")
    run["decision"] = "approved" if d.approve else "rejected"
    steps = len(run[run["chosen"]]["result"]["plan"]) if d.approve else 0
    entry = {"at": time.strftime("%H:%M:%S", time.gmtime()), "case": run["case"],
             "decision": run["decision"], "simulated": True, "steps": steps}
    _audit.append(entry)
    return entry


@app.get("/api/audit")
def audit() -> list[dict]:
    return _audit[-50:]


@app.get("/api/eval")
def get_eval() -> dict:
    if not _eval:
        _eval.update(evaluate.run())
    return _eval


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
