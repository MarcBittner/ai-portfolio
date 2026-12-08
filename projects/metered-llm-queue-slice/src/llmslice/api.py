from __future__ import annotations

import re
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from llmslice import __version__
from llmslice.evaluate import evaluate
from llmslice.service import Rejected, Slice

ROOT = Path(__file__).resolve().parents[2]
STATIC = Path(__file__).parent / "static"
FILES = {"assessment": ROOT / "docs" / "ASSESSMENT.md", "terraform": ROOT / "infra" / "terraform" / "main.tf"}
slice_ = Slice()


def _worker(stop: threading.Event) -> None:
    while not stop.is_set():
        if not slice_.work_one():
            time.sleep(0.05)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    stop = threading.Event()
    for _ in range(3):
        threading.Thread(target=_worker, args=(stop,), daemon=True).start()
    yield
    stop.set()


app = FastAPI(title="metered-llm-queue-slice", version=__version__, lifespan=lifespan)


class Ask(BaseModel):
    question: str = Field(max_length=2000)
    chaos: str = ""


class Decision(BaseModel):
    approve: bool


def _user(request: Request) -> str:
    # The demo has no sign-in; the deployed design takes this from the verified token's subject.
    sid = request.headers.get("x-demo-user", "")
    return sid if re.fullmatch(r"[a-z0-9]{6,32}", sid) else "anonymous"


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[-1].strip() or (request.client.host if request.client else "")


def _public(job: dict) -> dict:
    return {k: v for k, v in job.items() if k not in ("visitor", "user")}


@app.get("/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/ask", status_code=202)
def ask(body: Ask, request: Request):
    try:
        return _public(slice_.submit(_user(request), body.question, body.chaos, _visitor(request)))
    except Rejected as e:
        raise HTTPException(e.status, e.reason) from e


@app.get("/api/jobs/{jid}")
def job(jid: str, request: Request):
    j = slice_.jobs.get(jid)
    if not j or j["user"] != _user(request):
        raise HTTPException(404, "unknown job")
    return _public(j)


@app.post("/api/jobs/{jid}/decide")
def decide(jid: str, body: Decision, request: Request):
    try:
        return _public(slice_.decide(jid, body.approve, _user(request)))
    except Rejected as e:
        raise HTTPException(e.status, e.reason) from e


@app.get("/api/meter")
def meter(request: Request):
    return slice_.meter(_user(request))


@app.get("/api/eval")
def eval_report(weaken: bool = False):
    return evaluate(weaken)


@app.get("/doc/{name}", response_class=PlainTextResponse)
def doc(name: str):
    if name not in FILES:
        raise HTTPException(404, "unknown document")
    return FILES[name].read_text()
