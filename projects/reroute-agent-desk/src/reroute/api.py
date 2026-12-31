import secrets
import time
from collections import OrderedDict
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import agent, cache, evals, model, protocols
from .world import CLASSES, PORTS, REQUIRES, SHIPMENTS

app = FastAPI(title="Cargo reroute desk", docs_url=None, redoc_url=None)
PAGE = (Path(__file__).parent / "static" / "index.html").read_text()
threads: OrderedDict[str, dict] = OrderedDict()


class Ask(BaseModel):
    question: str = Field(min_length=1, max_length=400)
    switches: dict[str, bool] = {}


class Decide(BaseModel):
    thread: str
    decision: str = Field(pattern="^(approve|decline)$")


def view(state: dict, thread: str = "", cached: bool = False, ms: float = 0) -> dict:
    keys = ("kind", "answer", "outcome", "trace", "cost", "steps", "evidence", "quarantined", "rows", "order", "proposal", "rejected")
    out = {k: state[k] for k in keys if k in state}
    return {**out, "waiting": state["next"] == "approve", "thread": thread, "cached": cached, "ms": round(ms, 2)}


@app.get("/", response_class=HTMLResponse)
def home():
    return PAGE


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/world")
def world():
    return {"shipments": SHIPMENTS, "ports": PORTS, "classes": CLASSES, "requires": REQUIRES}


@app.post("/api/ask")
def ask(body: Ask):
    switches = {**agent.SWITCHES, **{k: v for k, v in body.switches.items() if k in agent.SWITCHES}}
    t0 = time.perf_counter()
    if hit := cache.get(body.question, switches):
        return view(hit, cached=True, ms=(time.perf_counter() - t0) * 1000)
    state = agent.ask(body.question, switches)
    ms = (time.perf_counter() - t0) * 1000
    cache.put(body.question, switches, state)
    thread = ""
    if state["next"] == "approve":
        thread = secrets.token_urlsafe(12)
        threads[thread] = state
        while len(threads) > 500:
            threads.popitem(last=False)
    return view(state, thread, ms=ms)


@app.post("/api/decide")
def decide(body: Decide):
    state = threads.pop(body.thread, None)
    if state is None:
        raise HTTPException(404, "That plan is no longer waiting. Ask again.")
    return view(agent.resume(state, body.decision))


@app.post("/api/eval")
def run_eval(switches: dict[str, bool] = Body(default={})):
    return evals.run({k: v for k, v in switches.items() if k in agent.SWITCHES})


@app.post("/api/note")
def note(body: Ask):
    state = agent.ask(body.question)
    return model.note(state.get("answer", ""))


@app.post("/mcp")
def mcp(req: dict = Body()):
    return protocols.mcp(req)


@app.get("/.well-known/agent-card.json")
def card(request: Request):
    return protocols.agent_card("https://" + request.headers.get("host", "localhost") + "/")


@app.post("/a2a")
def a2a(req: dict = Body()):
    return protocols.a2a(req)
