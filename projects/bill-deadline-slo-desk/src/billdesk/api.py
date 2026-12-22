from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import slo
from .world import STAGES, World

app = FastAPI(title="Bill deadline SLO desk")
world = World()
lock = Lock()
STATIC = Path(__file__).parent / "static"


class Who(BaseModel):
    who: str


class Postmortem(BaseModel):
    cause: str = Field(default="", max_length=300)
    action: str = Field(default="", max_length=300)
    owner: str = ""
    due: str = Field(default="", max_length=10)


def act(fn, *args):
    with lock:
        try:
            fn(*args)
        except KeyError as e:
            raise HTTPException(404, "No such incident.") from e
        except ValueError as e:
            raise HTTPException(409, str(e)) from e
        return world.view()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    with lock:
        return world.view()


@app.post("/api/reset")
def reset():
    return act(world.reset)


@app.post("/api/incidents/{ident}/command")
def command(ident: str, body: Who):
    return act(world.take_command, ident, body.who)


@app.post("/api/incidents/{ident}/runbook")
def runbook(ident: str):
    return act(world.run_runbook, ident)


@app.post("/api/incidents/{ident}/resolve")
def resolve(ident: str, body: Postmortem):
    return act(world.resolve, ident, body.cause, body.action, body.owner, body.due)


@app.post("/api/on-call")
def on_call(body: Who):
    return act(world.relieve, body.who)


@app.get("/rules.yaml", response_class=PlainTextResponse)
def rules():
    return slo.prometheus_rules(STAGES)


@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    with lock:
        out = []
        for name, idx in (("bill_stage_total", 0), ("bill_stage_failed_total", 1)):
            out.append(f"# TYPE {name} counter")
            out += [f'{name}{{stage="{k}"}} {sum(h[idx] for h in s)}' for k, s in world.series.items()]
        return "\n".join(out) + "\n"
