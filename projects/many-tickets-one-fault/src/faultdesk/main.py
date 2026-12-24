"""HTTP side. Nothing is stored: the browser holds the files and the accepted changes and sends them each time."""
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import sample_files, triage
from .evidence import Unreadable

MAX_BYTES = 2_000_000
app = FastAPI(title="Many tickets, one fault")


class Change(BaseModel):
    target: str = Field(min_length=1, max_length=80)
    text: str = Field(max_length=10_000)


class Case(BaseModel):
    files: dict[str, str] = Field(max_length=40)
    changes: list[Change] = Field(default_factory=list, max_length=30)

    def parts(self):
        return self.files, [c.model_dump() for c in self.changes]


class Proposal(Case):
    proposal: Change


@app.middleware("http")
async def size_limit(request: Request, call_next):
    if request.method == "POST":
        body = b""
        async for part in request.stream():
            body += part
            if len(body) > MAX_BYTES:
                return JSONResponse({"detail": f"The files are larger than {MAX_BYTES // 1_000_000} MB together."}, 413)
        request._body = body
    return await call_next(request)


@app.exception_handler(Unreadable)
def unreadable(_: Request, e: Unreadable):
    return JSONResponse({"detail": "These files can not be used yet.", "problems": e.problems[:30]}, 422)


@app.exception_handler(triage.Refused)
def refused(_: Request, e: triage.Refused):
    return JSONResponse({"detail": str(e)}, 409)


@app.exception_handler(RequestValidationError)
def bad_request(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    return JSONResponse({"detail": f"This part of the request can not be read: {first['loc'][-1]} ({first['msg']})."}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return {"files": sample_files()}


@app.post("/api/triage")
def get_report(case: Case):
    return triage.report(*case.parts())


@app.post("/api/rehearse")
def get_rehearsal(p: Proposal):
    return triage.rehearse(*p.parts(), p.proposal.model_dump())


@app.post("/api/apply")
def apply(p: Proposal):
    return triage.accept(*p.parts(), p.proposal.model_dump())


web = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if web.is_dir():
    app.mount("/", StaticFiles(directory=web, html=True))
