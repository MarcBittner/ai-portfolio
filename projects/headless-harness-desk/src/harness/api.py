import asyncio
import contextlib
import os
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import gate, mapper, spec, steps, store

STATIC = Path(__file__).parent / "static"
STEP_SECONDS = float(os.environ.get("HARNESS_STEP_SECONDS", "0.04"))
WS = r"^[0-9a-f]{32}$"
Tenant = Literal["cedar", "lumen"]


async def work():
    worker, generation = "worker-1", 1
    while True:
        if store.db().execute("SELECT 1 FROM run WHERE worker='lost'").fetchone():
            generation += 1
            worker = f"worker-{generation}"
        try:
            busy = store.tick(worker)
        except Exception as exc:  # a broken run must not stop every other tenant's queue
            print("tick failed:", exc, flush=True)
            busy = False
        await asyncio.sleep(STEP_SECONDS if busy else 0.2)


@contextlib.asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(work()) if STEP_SECONDS > 0 else None
    yield
    if task:
        task.cancel()


app = FastAPI(title="Headless harness desk", lifespan=lifespan)


class Who(BaseModel):
    ws: str = Field(pattern=WS)
    tenant: Tenant = "cedar"


class Edit(Who):
    spec: str = Field(max_length=spec.MAX_CHARS)


class Run(Who):
    repeats: int = Field(default=20, ge=2, le=30)
    delay: int = Field(default=0, ge=0, le=60)


class Sentence(Who):
    text: str = Field(max_length=200)


class Accept(Sentence):
    step: str = Field(max_length=20)


class Quarantine(Who):
    name: str = Field(max_length=200)
    reason: str = Field(default="", max_length=200)


def refuse(message):
    raise HTTPException(422, message)


def view(ws: str, tenant: str) -> dict:
    with store.lock:
        doc = store.workspace(ws)[tenant]
        runs = store.runs(ws, tenant)
        try:
            _, unknown = store.compile_spec(doc["spec"], doc["maps"])
            error = None
        except spec.SpecError as exc:
            unknown, error = [], str(exc)
        verdict = gate.assess(doc["spec"], doc["maps"], doc["quarantine"], runs)
        return {
            "tenants": {k: v["name"] for k, v in store.TENANTS.items()},
            "rules": {k: store.TENANTS[tenant][k] for k in ("refer_at", "max_value")},
            "spec": doc["spec"], "maps": doc["maps"], "unknown": unknown, "error": error,
            "cost": {k: doc[k] for k in ("model_calls", "tokens", "reused")},
            "runs": [{k: r[k] for k in ("id", "status", "cursor", "total", "repeats", "resumed")} for r in runs],
            "gate": verdict, "events": store.events(ws),
            "library": [p.replace("{}", "…") for _, _, p, _ in steps.LIBRARY],
        }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/state")
def state(ws: Annotated[str, Query(pattern=WS)], tenant: Tenant = "cedar"):
    return view(ws, tenant)


@app.post("/api/spec")
def edit(body: Edit):
    try:
        spec.parse(body.spec)
    except spec.SpecError as exc:
        refuse(str(exc))
    with store.lock:
        doc = store.workspace(body.ws)
        doc[body.tenant]["spec"] = body.spec
        store.save(body.ws, doc)
    return view(body.ws, body.tenant)


@app.post("/api/propose")
def propose(body: Sentence):
    if body.text not in view(body.ws, body.tenant)["unknown"]:
        refuse("text: not an unmatched step of this spec")
    proposal = mapper.propose(body.text, body.ws)
    if proposal["source"] != "word rules":
        with store.lock:
            doc = store.workspace(body.ws)
            doc[body.tenant]["model_calls"] += 1
            doc[body.tenant]["tokens"] += proposal["tokens"]
            store.save(body.ws, doc)
    return proposal


@app.post("/api/accept")
def accept(body: Accept):
    sentence = mapper.fill(body.step, body.text) if body.step in steps.BY_ID else None
    if not sentence:
        refuse("step: it cannot take the values written in this sentence")
    with store.lock:
        if body.text not in view(body.ws, body.tenant)["unknown"]:
            refuse("text: not an unmatched step of this spec")
        doc = store.workspace(body.ws)
        doc[body.tenant]["maps"][body.text] = sentence
        store.save(body.ws, doc)
        store.log(body.ws, body.tenant, None, f"a person accepted: '{body.text}' means '{sentence}'")
    return view(body.ws, body.tenant)


@app.post("/api/run")
def run(body: Run):
    try:
        store.enqueue(body.ws, body.tenant, body.repeats, body.delay)
    except ValueError as exc:
        refuse(str(exc))
    return view(body.ws, body.tenant)


@app.post("/api/crash")
def crash(body: Who):
    if not store.crash(body.ws):
        refuse("run: nothing is running just now")
    return view(body.ws, body.tenant)


@app.post("/api/quarantine")
def quarantine(body: Quarantine):
    with store.lock:
        rows = {r["name"]: r for r in view(body.ws, body.tenant)["gate"]["rows"]}
        doc = store.workspace(body.ws)
        held = doc[body.tenant]["quarantine"]
        if held.pop(body.name, None) is None:
            if rows.get(body.name, {}).get("state") != "flaky":
                refuse("name: only a flaky scenario can be set aside")
            if not body.reason.strip():
                refuse("reason: say why it is set aside")
            held[body.name] = body.reason.strip()
            store.log(body.ws, body.tenant, None, f"set aside '{body.name}': {body.reason.strip()}")
        else:
            store.log(body.ws, body.tenant, None, f"'{body.name}' counts again")
        store.save(body.ws, doc)
    return view(body.ws, body.tenant)


@app.get("/api/gate")
def ci_gate(ws: Annotated[str, Query(pattern=WS)], tenant: Tenant = "cedar"):
    """For a pipeline: 200 when the spec may be promoted, 409 when not."""
    verdict = view(ws, tenant)["gate"]
    body = {"promote": verdict["promote"], "run": verdict["run"], "reasons": verdict["reasons"]}
    return JSONResponse(body, 200 if verdict["promote"] else 409)


@app.post("/api/reset")
def reset(body: Who):
    store.reset(body.ws)
    return view(body.ws, body.tenant)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
