import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .engine import Desk, Refused

app = FastAPI(title="Developer autofix platform")
desk = Desk()
lock = threading.Lock()
PAGE = Path(__file__).parent / "static" / "index.html"


class Review(BaseModel):
    actor: str = Field(max_length=40)
    approve: bool
    reason: str = Field(default="", max_length=200)


def run(fn, *args):
    with lock:
        try:
            return fn(*args)
        except KeyError:
            raise HTTPException(404, "No such finding.") from None
        except Refused as e:
            raise HTTPException(409, str(e)) from None


def state():
    rows = [desk.view(i) for i in desk.findings]
    return {"findings": rows, "metrics": desk.metrics(), "audit": desk.audit[:30]}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/state")
def get_state():
    return run(state)


@app.post("/api/reset")
def reset():
    run(desk.reset)
    return run(state)


@app.post("/api/findings/{fid}/draft")
def draft(fid: str):
    return run(desk.draft, fid)


@app.post("/api/findings/{fid}/pull-request")
def pull_request(fid: str):
    return run(desk.open_pr, fid)


@app.post("/api/findings/{fid}/review")
def review(fid: str, body: Review):
    return run(desk.review, fid, body.actor, body.approve, body.reason)


@app.post("/api/findings/{fid}/isolate")
def isolate(fid: str):
    return run(desk.isolate, fid, True)


@app.post("/api/findings/{fid}/restore")
def restore(fid: str):
    return run(desk.isolate, fid, False)
