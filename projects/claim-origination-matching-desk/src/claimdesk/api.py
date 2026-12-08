"""FastAPI service: origination, review queue, consent-gated matching, eval, tool schemas."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__, evaluate, llm, narrate, origination
from .data import AUTHORITIES, CLAIMS, NOTICES, PEOPLE, SOURCE_LABELS
from .matching import match
from .review import Audit, Queue

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="claim-origination-matching-desk", version=__version__)
AUDIT = Audit()
QUEUE = Queue(AUDIT)
_EVAL: dict = {}


class RunReq(BaseModel):
    notice_id: str | None = None
    text: str | None = Field(default=None, max_length=4000)
    use_llm: bool = True


class DecideReq(BaseModel):
    approve: bool
    reviewer: str = Field(default="reviewer", max_length=40)
    note: str = Field(default="", max_length=300)


class MatchReq(BaseModel):
    person_id: str
    granted: list[str]
    use_llm: bool = True


def _visitor(req: Request) -> str:
    return req.headers.get("x-forwarded-for", req.client.host if req.client else "").split(",")[0]


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "gateway": llm.configured(),
            "cases": len(QUEUE.cases)}


@app.get("/notices")
def notices() -> list[dict]:
    return [{"id": n["id"], "text": n["text"]} for n in NOTICES]


@app.post("/origin/run")
def origin_run(body: RunReq, req: Request) -> dict:
    if body.notice_id:
        found = next((n for n in NOTICES if n["id"] == body.notice_id), None)
        if found is None:
            raise HTTPException(404, "unknown notice")
        text, nid = found["text"], found["id"]
    elif body.text and body.text.strip():
        text, nid = body.text.strip(), "pasted"
    else:
        raise HTTPException(422, "give notice_id or text")
    case = origination.run(text)
    d = case.to_dict()
    memo = narrate.memo(case, use_llm=body.use_llm and case.verdict == "refer",
                        visitor=_visitor(req))
    if case.verdict != "refer":
        memo["note"] = "no model call: code resolved this notice without one"
    rec = QUEUE.submit(nid, d, memo)
    rec["authority_text"] = origination.authority_text(case.authorities)
    return rec


@app.get("/cases")
def cases() -> list[dict]:
    return QUEUE.list()


@app.post("/cases/{cid}/decide")
def decide(cid: str, body: DecideReq) -> dict:
    try:
        return QUEUE.decide(cid, body.approve, body.reviewer, body.note)
    except KeyError:
        raise HTTPException(404, "unknown case") from None
    except ValueError as e:
        raise HTTPException(409, str(e)) from None


@app.get("/people")
def people() -> dict:
    return {"people": {k: {"name": v["name"], "default_consent": v["default_consent"]}
                       for k, v in PEOPLE.items()},
            "sources": SOURCE_LABELS, "claims": CLAIMS}


@app.post("/match")
def do_match(body: MatchReq, req: Request) -> dict:
    if body.person_id not in PEOPLE:
        raise HTTPException(404, "unknown person")
    unknown = set(body.granted) - set(SOURCE_LABELS)
    if unknown:
        raise HTTPException(422, "unknown source: " + ", ".join(sorted(unknown)))
    out = match(body.person_id, body.granted)
    out["summary"] = narrate.match_summary(out, use_llm=body.use_llm, visitor=_visitor(req))
    AUDIT.add("match_run", {"person": body.person_id, "granted": out["granted"],
                            "read": [e["source"] for e in out["access_log"]]})
    return out


@app.get("/audit")
def audit() -> dict:
    return {"valid": AUDIT.verify(), "entries": AUDIT.entries[-50:]}


@app.get("/eval")
def eval_report() -> dict:
    if not _EVAL:
        _EVAL.update(evaluate.run())
    return _EVAL


@app.get("/tools")
def tools() -> list[dict]:
    return [
        {"name": "extract_notice", "description": "Extract structured facts from an incident notice",
         "input_schema": {"type": "object", "properties": {"text": {"type": "string"}},
                          "required": ["text"]}},
        {"name": "assess_case", "description": "Score a notice and return verdict, factors, authorities",
         "input_schema": {"type": "object", "properties": {"text": {"type": "string"}},
                          "required": ["text"]}},
        {"name": "match_claims", "description": "Match a person to open claims using only granted sources",
         "input_schema": {"type": "object",
                          "properties": {"person_id": {"type": "string"},
                                         "granted": {"type": "array",
                                                     "items": {"enum": sorted(SOURCE_LABELS)}}},
                          "required": ["person_id", "granted"]}},
        {"name": "decide_case", "description": "Approve or reject a referred case (human only)",
         "input_schema": {"type": "object",
                          "properties": {"case_id": {"type": "string"}, "approve": {"type": "boolean"}},
                          "required": ["case_id", "approve"]}},
    ]


@app.get("/authorities")
def authorities() -> dict:
    return AUTHORITIES


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


