from __future__ import annotations

import hmac
import secrets
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import evaluate, llm, retire
from .narrate import note
from .plan import build
from .samples import SAMPLES
from .template import BadInput, load

app = FastAPI(title="CloudFormation to Terraform, zero-change import")
HERE = Path(__file__).parent
KEY = secrets.token_bytes(32)
AUDIT: list[dict] = []


class StackIn(BaseModel):
    template: str = Field(max_length=60_000)
    live: dict = {}
    adopt: bool = False


class ImportIn(StackIn):
    approver: str = ""


class RetireIn(StackIn):
    receipt: str = ""
    retain: bool = False


def _plan(body: StackIn) -> dict:
    if len(str(body.live)) > 100_000:
        raise HTTPException(413, "running state too large for this demo")
    try:
        return build(load(body.template), body.live, body.adopt)
    except BadInput as exc:
        raise HTTPException(422, str(exc)) from exc
    except (TypeError, ValueError, KeyError, AttributeError, RecursionError) as exc:
        raise HTTPException(422, "a value in the template or running state has an unexpected shape") from exc


def _receipt(digest: str) -> str:
    return hmac.new(KEY, digest.encode(), "sha256").hexdigest()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "llm_gateway": llm.configured()}


@app.get("/api/samples")
def samples() -> dict:
    return SAMPLES


@app.post("/api/plan")
def plan(body: StackIn) -> dict:
    return _plan(body)


@app.post("/api/import")
def do_import(body: ImportIn) -> dict:
    p = _plan(body)
    who = body.approver.strip()[:40]
    if p["state"] != "ready":
        ok, why = False, f"Refused: {p['headline']} Fix the code until the plan shows no changes."
    elif not who:
        ok, why = False, "Refused: an approver name is required."
    else:
        ok, why = True, f"Imported {len(p['resources'])} resources (simulated). Nothing running was changed."
    AUDIT.append({"at": time.strftime("%H:%M:%S UTC", time.gmtime()), "approver": who, "state": p["state"], "result": why})
    del AUDIT[:-20]
    return {"imported": ok, "message": why, "receipt": _receipt(p["digest"]) if ok else ""}


@app.post("/api/retire")
def do_retire(body: RetireIn) -> dict:
    p = _plan(body)
    imported = hmac.compare_digest(body.receipt.encode(), _receipt(p["digest"]).encode())
    return retire.check(p, imported, body.retain)


@app.post("/api/note")
def do_note(body: StackIn, request: Request) -> dict:
    return note(_plan(body), visitor=request.client.host if request.client else "")


@app.get("/api/audit")
def audit() -> list:
    return AUDIT[::-1]


@app.get("/api/eval")
def eval_() -> dict:
    return evaluate.run()


@app.get("/api/skill", response_class=PlainTextResponse)
def skill() -> str:
    return (HERE / "SKILL.md").read_text()
