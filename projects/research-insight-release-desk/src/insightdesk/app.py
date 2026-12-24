import os
import re
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import answer, checks, evals, llm, mcp, store
from .data import CASES, RESPONSES, STUDY

app = FastAPI(title="Research insight release desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_CASES = 5


class Guards(BaseModel):
    cite: bool = True
    planted: bool = True
    pii: bool = True
    backstop: bool = False


class Config(BaseModel):
    retrieval: Literal["keyword", "hybrid"] = "hybrid"
    prompt: Literal["v1", "v2", "v3"] = "v2"
    guards: Guards = Guards()


class Ask(Config):
    question: str = Field(min_length=3, max_length=300)


class NewCase(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    gold: list[str] = Field(max_length=6)


def session(x_session: str = "") -> str:
    return x_session if re.fullmatch(r"[\w-]{1,64}", x_session) else "shared"


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/study")
def study() -> dict:
    return {"study": STUDY, "responses": RESPONSES, "cases": CASES, "prompts": llm.PROMPTS}


@app.post("/api/ask")
def ask(body: Ask, x_session: str = Header("")) -> dict:
    sid = session(x_session)
    case = next((c for c in CASES if c["question"] == body.question.strip()), None)
    out = answer.run(body.question.strip(), body.retrieval, body.prompt, body.guards.model_dump(),
                     case_id=case["id"] if case else "", visitor=sid)
    by_id = {h["id"]: h["text"] for h in out["hits"]}
    said = checks.sentences(out["answer"])
    quiet = checks.abstains(out["answer"])
    unsupported = not quiet and not all(checks.supported(s, by_id) for s in said)
    out["support"] = [] if quiet else [{"claim": s, "ok": checks.supported(s, by_id)} for s in said]
    out["trace_id"] = store.visitor(sid).record(out, quiet and bool(out["hits"]), unsupported)
    return out


@app.post("/api/release")
def release(body: Config, x_session: str = Header("")) -> dict:
    sid = session(x_session)
    return evals.release(body.model_dump(), store.visitor(sid).cases, visitor=sid)


@app.get("/api/monitor")
def monitor(x_session: str = Header("")) -> dict:
    v = store.visitor(session(x_session))
    return {**v.overview(), "cases": v.cases}


@app.get("/api/trace/{trace_id}")
def trace(trace_id: int, x_session: str = Header("")) -> dict:
    d = store.visitor(session(x_session)).trace(trace_id)
    if not d:
        raise HTTPException(404, "No such trace")
    return d


@app.post("/api/cases")
def add_case(body: NewCase, x_session: str = Header("")) -> dict:
    v = store.visitor(session(x_session))
    known = {r["id"] for r in RESPONSES}
    if any(g not in known for g in body.gold):
        raise HTTPException(422, "Unknown response id")
    with v.lock:
        if len(v.cases) >= MAX_CASES:
            raise HTTPException(409, f"At most {MAX_CASES} added cases. Press Reset to start over.")
        case = {"id": f"u{len(v.cases) + 1:02d}", "question": body.question.strip(), "gold": body.gold,
                "kind": "added from a trace"}
        v.cases.append(case)
    return case


@app.delete("/api/cases")
def reset_cases(x_session: str = Header("")) -> dict:
    v = store.visitor(session(x_session))
    with v.lock:
        v.cases.clear()
    return {"cases": []}


@app.post("/mcp")
def mcp_endpoint(msg: dict, x_session: str = Header("")) -> Response:
    reply = mcp.handle(msg, session(x_session))
    return JSONResponse(reply) if reply else Response(status_code=202)


if WEB.is_dir():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(WEB / "index.html")
