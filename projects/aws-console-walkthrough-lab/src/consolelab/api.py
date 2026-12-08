from __future__ import annotations

import json
import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, Response

from . import evaluate, llm, narrate
from .account import KINDS, TITLES, build
from .diagnose import diagnose

STATIC = Path(__file__).parent / "static"


def _prewarm() -> None:
    for kind in KINDS:
        s = build(kind, 0)
        narrate.trainer_note(diagnose(s), s.account, visitor="prewarm")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if llm.configured() and os.environ.get("PREWARM", "1") == "1":
        threading.Thread(target=_prewarm, daemon=True).start()
    yield


app = FastAPI(title="aws-console-walkthrough-lab", version="0.1.0", lifespan=lifespan)
_eval: dict = {}


def _scenario(sid: str):
    kind, _, seed = sid.rpartition("-")
    if kind not in KINDS or not seed.isdigit():
        raise HTTPException(404, "unknown scenario")
    return build(kind, int(seed))


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": llm.configured()}


@app.get("/api/scenarios")
def scenarios():
    return [{"kind": k, "title": TITLES[k], "id": f"{k}-0", "variants": [f"{k}-{i}" for i in range(6)]} for k in KINDS]


@app.get("/api/scenarios/{sid}")
def scenario(sid: str):
    s = _scenario(sid)
    return {"id": s.id, "kind": s.kind, "title": s.title, "symptom": s.symptom, "account": s.account, "task": s.task}


@app.post("/api/scenarios/{sid}/diagnose")
def run_diagnose(sid: str):
    s = _scenario(sid)
    rec = diagnose(s)
    return {**rec, "healthy_control": s.fault is None}


@app.post("/api/scenarios/{sid}/note")
def note(sid: str, x_visitor: str = Header(default="")):
    s = _scenario(sid)
    return narrate.trainer_note(diagnose(s), s.account, visitor=x_visitor)


@app.get("/api/eval")
def eval_report():
    if not _eval:
        _eval.update(evaluate.run(6))
    return _eval


@app.get("/api/dataset.jsonl")
def dataset(per_kind: int = 6):
    lines = []
    for kind in KINDS:
        for seed in range(min(per_kind, 24)):
            rec = diagnose(build(kind, seed))
            if not rec["problems"] and rec["steps"]:
                lines.append(json.dumps({k: rec[k] for k in ("id", "kind", "symptom", "root_cause", "steps", "cli", "terraform", "lesson", "verification")}))
    return Response("\n".join(lines) + "\n", media_type="application/x-ndjson", headers={"content-disposition": "attachment; filename=console-walkthroughs.jsonl"})


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
