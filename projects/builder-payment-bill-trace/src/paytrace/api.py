"""The page and its REST calls. A visitor is a random cookie and has an own copy of the example."""

import logging
import os
import re
import secrets
import tempfile
import threading
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import count, example, flow

HERE = Path(__file__).parent
STATIC = HERE / "static"
DOCS = Path(os.environ.get("DOCS_DIR", HERE.parent.parent / "docs"))
MAX_DESKS = 200
DATA_DIR = Path(tempfile.gettempdir()) / "paytrace"
LOCK = threading.Lock()

app = FastAPI(title="builder-payment-bill-trace",
              description="Check each line of a construction loan payment request back to a bill.")
log = logging.getLogger("paytrace")


class PaperIn(BaseModel):
    choice: str = Field(pattern="^(right|renumbered|letter)$")


class ApproveIn(BaseModel):
    version: int = Field(ge=1, le=20)
    lines: list[str] = Field(min_length=1, max_length=6)


def _visitor(request: Request, response: Response) -> str:
    vid = request.cookies.get("v", "")
    if not re.fullmatch(r"[0-9a-f]{32}", vid):
        vid = secrets.token_hex(16)
        response.set_cookie("v", vid, httponly=True, samesite="lax", max_age=86400)
    return vid


def _path(vid: str) -> Path:
    return DATA_DIR / f"{vid}.sqlite"


def _with_desk(request: Request, response: Response, work):
    """One request at a time: the demo is small, and SQLite has one writer anyway."""
    vid = _visitor(request, response)
    with LOCK:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if not _path(vid).exists():
            old = sorted(DATA_DIR.glob("*.sqlite"), key=lambda p: p.stat().st_mtime)
            for stale in old[: max(0, len(old) - MAX_DESKS + 1)]:
                stale.unlink(missing_ok=True)
        desk = flow.Desk(_path(vid))
        try:
            return work(desk)
        except flow.Refused as exc:
            raise HTTPException(409, str(exc)) from None
        finally:
            desk.close()


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", include_in_schema=False)
def page():
    return FileResponse(STATIC / "index.html")


def _model_name(model_id: str) -> str:
    """"claude-name-5-6" becomes "Claude Name 5.6"."""
    family, *version = model_id.removeprefix("claude-").split("-")
    return f"Claude {family.title()} {'.'.join(version)}".strip()


@app.get("/api/start")
def start():
    """What the builder asks for, before anything is checked."""
    case = example.case()
    readings = count.readings_of(case)
    lines = [(line["budget_line"], count.reader.cents(line["amount"]))
             for line in readings["request"].fields["lines"]]
    return {
        "lines": [{"line": name, "asked_gross": gross, "payable": count.split(gross)[1]} for name, gross in lines],
        "papers": [{"id": p["id"], "title": p["title"]} for p in case["papers"]],
        "choices": example.CHOICES, "model_name": _model_name(count.reader.STORE.get("model", "")),
        "recorded": count.reader.STORE.get("date"),
    }


@app.get("/api/state")
def state(request: Request, response: Response):
    return _with_desk(request, response, lambda desk: desk.state())


@app.post("/api/check")
def run_check(request: Request, response: Response):
    return _with_desk(request, response, lambda desk: desk.check())


@app.post("/api/paper")
def send(body: PaperIn, request: Request, response: Response):
    return _with_desk(request, response, lambda desk: desk.send(body.choice))


@app.post("/api/approve")
def approve(body: ApproveIn, request: Request, response: Response):
    return _with_desk(request, response, lambda desk: desk.approve(body.version, body.lines))


@app.post("/api/reset")
def reset(request: Request, response: Response):
    vid = _visitor(request, response)
    with LOCK:
        _path(vid).unlink(missing_ok=True)
    return _with_desk(request, response, lambda desk: desk.state())


@app.get("/api/paper/{paper_id}")
def paper(paper_id: str, request: Request, response: Response, version: int = 0):
    """The paper as the builder sent it in that version, or the one already paid."""
    if paper_id == "paid-bill":
        return example.paid_paper()
    result = _with_desk(request, response, lambda desk: desk.state())
    choice = result["choice"] or "first"
    if 0 < version < result["version"]:
        choice = _with_desk(request, response, lambda desk: desk.reader.execute(
            "SELECT choice FROM findings WHERE version = ?", (version,)).fetchone()[0])
    for p in flow.papers_for(choice):
        if p["id"] == paper_id:
            return p
    raise HTTPException(404, "There is no such paper.")


@lru_cache(maxsize=1)
def _count():
    return count.run()


@app.get("/api/count")
def counted():
    return _count()


@app.get("/workflow", response_class=PlainTextResponse, include_in_schema=False)
def workflow():
    return (DOCS / "workflow.md").read_text()


@app.get("/runbook", response_class=PlainTextResponse, include_in_schema=False)
def runbook():
    return (DOCS / "runbook.md").read_text()
