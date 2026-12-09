from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import assist, evalrun
from .board import CLASSES, SIZE, sample
from .fixes import propose
from .rules import check

app = FastAPI(title="pcb-netclass-review-desk")
STATIC = Path(__file__).parent / "static"


class Step(BaseModel):
    kind: str = Field(pattern="^(assign|fix)$")
    target: str = Field(max_length=80)
    value: str = Field(default="", max_length=40)


class State(BaseModel):
    """The approved steps, in order. The server replays them, so it keeps nothing between visitors."""
    steps: list[Step] = Field(default=[], max_length=30)


class Explain(State):
    violation: str = Field(max_length=80)


class Suggest(State):
    net: str = Field(max_length=40)


def replay(steps: list[Step]) -> tuple[dict, list[str]]:
    board, log = sample(), []
    for s in steps:
        if s.kind == "assign":
            if s.target not in board["nets"] or s.value not in CLASSES:
                raise HTTPException(422, "unknown net or class")
            board["nets"][s.target]["class"] = s.value
            log.append(f"assigned {s.target} to {CLASSES[s.value]['label']}")
        else:
            found = check(board)
            v = next((v for v in found if v["id"] == s.target), None)
            fix = propose(board, v, found) if v else {"ok": False}
            if not fix["ok"]:
                raise HTTPException(409, f"no verified fix for {s.target}")
            board = fix["board"]
            log.append(f"applied: {fix['summary']}")
    return board, log


def public(fix: dict) -> dict:
    return {k: v for k, v in fix.items() if k != "board"}


def visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[-1].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.post("/api/review")
def review(state: State) -> dict:
    board, log = replay(state.steps)
    found = check(board)
    return {"size": SIZE, "classes": CLASSES, "board": board, "log": log,
            "violations": [{**v, "fix": public(propose(board, v, found))} for v in found],
            "unclassified": [n for n, i in board["nets"].items() if not i["class"]]}


@app.post("/api/suggest")
def suggest(body: Suggest, request: Request) -> dict:
    board, _ = replay(body.steps)
    if body.net not in board["nets"]:
        raise HTTPException(422, "unknown net")
    return assist.suggest_class(body.net, [n for n in board["nets"] if n != body.net], visitor(request))


@app.post("/api/explain")
def explain(body: Explain, request: Request) -> dict:
    board, _ = replay(body.steps)
    found = check(board)
    v = next((v for v in found if v["id"] == body.violation), None)
    if not v:
        raise HTTPException(404, "that violation is no longer on the board")
    return assist.explain(v, propose(board, v, found), visitor(request))


@lru_cache(maxsize=1)
def _eval() -> dict:
    return evalrun.run()


@app.get("/api/eval")
def evaluation() -> dict:
    return _eval()
