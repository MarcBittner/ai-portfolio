from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import physics, proposer, review, sample

app = FastAPI(title="Verified copilot on a schematic canvas", version="0.1.0",
              description="Synthetic sensor board, rule checks, ghost edits, reviewed checkpoints and a gated BOM.")
sessions = review.Sessions()
STATIC = Path(os.environ.get("STATIC_DIR", Path(__file__).parent / "static"))
COOKIE = "aid"


class Ask(BaseModel):
    finding_id: str = Field(max_length=120)
    use_model: bool = False


class Decision(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    reviewer: str = Field(min_length=1, max_length=60)


def _session(request: Request, response: Response) -> review.Session:
    sid, session = sessions.get(request.cookies.get(COOKIE))
    response.set_cookie(COOKIE, sid, httponly=True, samesite="lax", max_age=3600 * 6)
    return session


def _proposal(session: review.Session, proposal_id: str) -> dict:
    p = session.proposals.get(proposal_id)
    if p is None:
        raise HTTPException(404, "no such proposal")
    return p


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/state")
def state(request: Request, response: Response) -> dict:
    return _session(request, response).view() | {"model_available": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/reset")
def reset(request: Request, response: Response) -> dict:
    sid, _ = sessions.get(request.cookies.get(COOKIE))
    response.set_cookie(COOKIE, sid, httponly=True, samesite="lax", max_age=3600 * 6)
    return sessions.reset(sid).view() | {"model_available": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/api/sample.net", response_class=PlainTextResponse)
def sample_file() -> str:
    return sample.netlist()


@app.post("/api/proposals", status_code=201)
def create_proposal(body: Ask, request: Request, response: Response) -> dict:
    session = _session(request, response)
    finding = next((f for f in physics.check(session.design) if f["id"] == body.finding_id), None)
    if finding is None:
        raise HTTPException(404, "no such open finding")
    for p in session.proposals.values():
        if p["finding_id"] == finding["id"] and p["status"] == "pending":
            return p
    visitor = request.headers.get("x-forwarded-for", "anon").split(",")[0]
    result = proposer.propose(session.design, finding, body.use_model, visitor)
    pid = f"p{next(session.ids)}"
    proposal = {"id": pid, "finding_id": finding["id"], "rule": finding["rule"], "status": "pending",
                "reviewer": None, "ghost": None, **result}
    session.proposals[pid] = proposal
    session.refresh_ghosts()
    return proposal


@app.post("/api/proposals/{proposal_id}/recheck")
def recheck(proposal_id: str, request: Request, response: Response) -> dict:
    session = _session(request, response)
    p = _proposal(session, proposal_id)
    if not p["change"]:
        raise HTTPException(409, "this proposal has no change to re-check")
    return review.recheck(session.design, p["finding_id"], p["change"])


@app.post("/api/proposals/{proposal_id}/decision")
def decide(proposal_id: str, body: Decision, request: Request, response: Response) -> dict:
    session = _session(request, response)
    p = _proposal(session, proposal_id)
    required = review.REVIEWERS[review.KIND_OF_RULE[p["rule"]]]
    if body.reviewer != required["name"]:
        raise HTTPException(403, f"{required['role']} {required['name']} is the required reviewer for this rule")
    if p["status"] != "pending":
        raise HTTPException(409, f"already {p['status']}")
    if body.decision == "approve":
        if not p["change"] or not physics.verify(session.design, p["finding_id"], p["change"])[0]:
            raise HTTPException(409, "this change no longer passes the checks")
        before = session.design
        session.design = physics.apply_change(before, p["change"])
        p["status"] = "approved"
        n = len(session.checkpoints) + 1
        session.checkpoints.append({
            "id": f"v{n}", "name": f"Approved: {p['finding_id']}", "reviewer": required["name"],
            "finding_id": p["finding_id"], "change": p["change"], "diff": review.design_diff(before, session.design),
            "at": review.now_str(), "findings_open": len(physics.check(session.design))})
    else:
        p["status"] = "rejected"
    p["reviewer"] = required["name"]
    return session.view() | {"model_available": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/api/bom/export", response_class=PlainTextResponse)
def bom_export(request: Request, response: Response) -> str:
    session = _session(request, response)
    open_errors = [f for f in physics.check(session.design) if f["severity"] == "error"]
    if open_errors:
        raise HTTPException(409, f"export blocked: {len(open_errors)} findings are still open")
    return review.bom_csv(session.design)


@app.get("/", include_in_schema=False)
def page() -> Response:
    index = STATIC / "index.html"
    if not index.is_file():
        return PlainTextResponse("web build missing: run npm run build in web/", status_code=503)
    return FileResponse(index)


if (STATIC / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")
