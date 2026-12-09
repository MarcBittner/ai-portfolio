from __future__ import annotations

import time
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import analyst, discovery, evaluate, llm, semantic

app = FastAPI(title="AI analyst pilot desk")
STATIC = Path(__file__).parent / "static"
_PILOTS: OrderedDict[str, dict] = OrderedDict()


def pilot(visitor: str) -> dict:
    state = _PILOTS.setdefault(visitor, {"requirements": [], "items": [], "audit": []})
    _PILOTS.move_to_end(visitor)
    while len(_PILOTS) > 200:
        _PILOTS.popitem(last=False)
    return state


@lru_cache(maxsize=1)
def eval_report() -> dict:
    return evaluate.report()


def _log(state: dict, event: str) -> None:
    state["audit"] = [*state["audit"], {"at": time.strftime("%H:%M:%S UTC", time.gmtime()), "event": event}][-40:]


def view(state: dict) -> dict:
    verdict = discovery.gate(state["requirements"], state["items"], eval_report()["gate_passed"])
    return state | {"gate": verdict, "spec": discovery.spec_markdown(state["requirements"], state["items"], verdict)}


class Notes(BaseModel):
    notes: str = Field(min_length=20, max_length=4000)
    use_model: bool = True


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=300)
    use_model: bool = True


class Decision(BaseModel):
    id: str = Field(max_length=20)
    decision: str = Field(min_length=3, max_length=300)


class Gap(BaseModel):
    question: str = Field(min_length=3, max_length=300)


@app.get("/health")
def health() -> dict:
    return {"ok": True, "gateway": llm.enabled()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/sample")
def sample() -> dict:
    return {"notes": discovery.SAMPLE_NOTES, "cases": len(evaluate.CASES)}


@app.get("/api/semantic.yml", response_class=PlainTextResponse)
def semantic_yaml() -> str:
    return semantic.to_yaml()


@app.get("/api/pilot")
def get_pilot(x_visitor_id: str = Header("anon")) -> dict:
    return view(pilot(x_visitor_id))


@app.post("/api/discover")
def discover(body: Notes, x_visitor_id: str = Header("anon")) -> dict:
    state = pilot(x_visitor_id)
    found = discovery.extract(body.notes, body.use_model, x_visitor_id)
    state["requirements"] = found["requirements"]
    state["items"] = discovery.open_items(found["requirements"])
    _log(state, f"extracted {len(found['requirements'])} requirements ({found['source']})")
    return view(state) | {"source": found["source"], "rejected_model_lines": found["rejected_model_lines"]}


@app.post("/api/decide")
def decide(body: Decision, x_visitor_id: str = Header("anon")) -> dict:
    state = pilot(x_visitor_id)
    item = next((i for i in state["items"] if i["id"] == body.id), None)
    if item is None:
        raise HTTPException(404, "no such item")
    item["decision"] = body.decision
    _log(state, f"human decided {body.id}: {body.decision}")
    return view(state)


@app.post("/api/gap")
def add_gap(body: Gap, x_visitor_id: str = Header("anon")) -> dict:
    state = pilot(x_visitor_id)
    if not any(i["text"] == body.question for i in state["items"]):
        n = sum(i["id"].startswith("A-") for i in state["items"]) + 1
        if n > 20:
            raise HTTPException(409, "open list is full for this demo session")
        state["items"].append({"id": f"A-{n}", "type": "unanswered question", "text": body.question,
                               "owner": "Product", "blocking": False, "decision": None})
        _log(state, f"analyst gap added: {body.question}")
    return view(state)


@app.post("/api/ask")
def ask(body: Question, x_visitor_id: str = Header("anon")) -> dict:
    return analyst.ask(body.question, body.use_model, x_visitor_id)


@app.post("/api/raw-sql")
def raw(body: Question, x_visitor_id: str = Header("anon")) -> dict:
    if reason := analyst.policy_refusal(body.question):
        raise HTTPException(400, reason)
    return analyst.raw_sql(body.question, x_visitor_id)


@app.get("/api/eval")
def get_eval() -> dict:
    return eval_report()


@app.post("/api/eval/{index}")
def eval_with_model(index: int, x_visitor_id: str = Header("anon")) -> dict:
    if not 0 <= index < len(evaluate.CASES):
        raise HTTPException(404, "no such case")
    return evaluate.score_case(index, use_model=True, visitor=x_visitor_id)
