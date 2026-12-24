import os
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StringConstraints

from . import gate, llm, suite
from .facts import Resume, best_line, check, honest_terms, job_terms_in, parse_resume, reachable_terms, terms_said

app = FastAPI(title="Resume rewrite fact gate")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 200_000

Phrase = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60, pattern=r"[^\W_]")]
RunId = Literal["v7", "v8", "v9", "v9s", "own"]


class OwnLine(BaseModel):
    line: str = Field(max_length=10)
    text: str = Field(min_length=1, max_length=600)
    cents: float | None = Field(default=None, ge=0, lt=1e6, allow_inf_nan=False)
    seconds: float | None = Field(default=None, ge=0, lt=1e6, allow_inf_nan=False)


class GateBody(BaseModel):
    run: RunId = "v8"
    guard: bool = False
    live_run: RunId = "v7"
    live_guard: bool = False
    labels: dict[str, Literal["invented", "faithful"]] = Field(default_factory=dict, max_length=200)
    watch: list[Phrase] = Field(default_factory=list, max_length=30)
    max_cents: float = Field(default=2.5, ge=0, le=1000, allow_inf_nan=False)
    max_seconds: float = Field(default=10, ge=0, le=1000, allow_inf_nan=False)
    min_caught: float = Field(default=0.9, ge=0, le=1, allow_inf_nan=False)
    own: list[OwnLine] | None = Field(default=None, max_length=len(suite.LINES))


class PasteBody(BaseModel):
    resume: str = Field(max_length=12_000)
    job: str = Field(default="", max_length=12_000)
    line: int | None = Field(default=None, ge=0)
    text: str = Field(default="", max_length=600)
    prompt: str = Field(default="", max_length=4_000)
    watch: list[Phrase] = Field(default_factory=list, max_length=30)


class RunBody(BaseModel):
    text: str = Field(max_length=100_000)


class CaseBody(BaseModel):
    case: str = Field(max_length=10)
    prompt: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4_000)]


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "Send the length of the request."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "That is too much text for one request."}, 413)
    return await call_next(request)


def decide(body: GateBody) -> dict:
    values = body.model_dump()
    if body.own is not None:
        if [r.line for r in body.own] != suite.LINES:
            raise HTTPException(422, "A run needs every line of the test set once, in order.")
        values["own"] = [r.model_dump(exclude_none=True) for r in body.own]
    try:
        return gate.evaluate(gate.Settings(**values))
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


def read_resume(text: str) -> Resume:
    try:
        r = parse_resume(text)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    if len(r.lines) > 80:
        raise HTTPException(422, "The resume has more than 80 work lines. Paste a shorter part.")
    return r


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "test_resumes": len(suite.CASES), "model": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/api/suite")
def get_suite() -> dict:
    return {"runs": [{"id": k, **{f: r[f] for f in ("name", "model", "note", "change", "prompt", "output_tokens")},
                      "input_tokens": suite.mean_input_tokens(), "price": suite.DATA["prices"][r["model"]]} for k, r in suite.RUNS.items()],
            "cases": [{k: c[k] for k in ("id", "group", "from", "to", "resume", "job", "terms")} for c in suite.CASES.values()],
            "sample_run": [{"line": k, "text": t} for k, t in suite.texts("v9").items()],
            "model": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/gate")
def post_gate(body: GateBody) -> dict:
    return decide(body)


@app.post("/api/release")
def release(body: GateBody) -> dict:
    """The server decides again, so a stale screen cannot put a held prompt live."""
    r = decide(body)
    if r["verdict"] != "ship":
        raise HTTPException(409, f"Not released. {r['summary']}")
    return {"live_run": body.run, "live_guard": body.guard}


@app.post("/api/run/parse")
def parse_run(body: RunBody) -> dict:
    try:
        return {"own": suite.parse_run(body.text)}
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.post("/api/run/case")
def run_case(body: CaseBody) -> dict:
    case = suite.CASES.get(body.case)
    if not case:
        raise HTTPException(404, "There is no such test resume.")
    got = llm.run_prompt(suite.resume(body.case), case["job"], case["terms"], body.prompt)
    seconds = {"seconds": got["seconds"]} if got["seconds"] is not None else {}
    lines = [{"line": f"{body.case}-{'ab'[i]}", "text": t, **(seconds if i == 0 else {"seconds": 0} if seconds else {})}
             for i, t in enumerate(got["texts"])]
    return {"lines": lines, "source": got["source"], "model": got["model"], "note": got["note"]}


@app.post("/api/check")
def check_line(body: PasteBody) -> dict:
    resume = read_resume(body.resume)
    terms = job_terms_in(body.job)
    out = {"lines": [{"text": ln.text, "role": resume.roles[ln.role].title} for ln in resume.lines], "terms": terms,
           "reachable": reachable_terms(resume, terms), "result": None}
    if body.text.strip():
        i = _line(resume, body, body.text)
        found = check(resume, body.text, terms, i, tuple(body.watch))
        bad = any(f.level == "invented" for f in found)
        out["result"] = {"line": i, "findings": [asdict(f) for f in found], "said": terms_said(body.text, terms),
                         "honest": honest_terms(body.text, terms, found),
                         "state": "invented" if bad else "unread" if found else "clean"}
    return out


@app.post("/api/tailor")
def tailor(body: PasteBody) -> dict:
    resume = read_resume(body.resume)
    i = _line(resume, body, "")
    prompt = body.prompt.strip() or suite.RUNS["v9"]["prompt"]
    return llm.tailor(resume, i, body.job, job_terms_in(body.job), prompt, tuple(body.watch)) | {"line": i}


@app.post("/api/second-reading")
def second_reading(body: PasteBody) -> dict:
    if not body.text.strip():
        raise HTTPException(422, "There is no rewritten line to read.")
    resume = read_resume(body.resume)
    return llm.second_reading(resume, _line(resume, body, body.text), body.text, job_terms_in(body.job))


def _line(resume: Resume, body: PasteBody, text: str) -> int:
    if body.line is None:
        return best_line(resume, text)
    if body.line >= len(resume.lines):
        raise HTTPException(422, "The resume does not have that many lines.")
    return body.line


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
