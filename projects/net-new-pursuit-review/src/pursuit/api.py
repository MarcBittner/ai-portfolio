from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import ai, rules
from .data import LETTERS, seed

app = FastAPI(title="net-new pursuit review")
lock = Lock()
deals = seed()


class Evidence(BaseModel):
    letter: str
    score: int = Field(ge=0, le=2)
    note: str = Field(max_length=200)


class Criterion(BaseModel):
    test: str = Field(min_length=3, max_length=80)
    target: str = Field(max_length=60)
    agreed: bool = False


class Weeks(BaseModel):
    weeks: int = Field(ge=1, le=52)


class Tco(BaseModel):
    tb: float = Field(gt=0, le=100_000)
    old_support: float = Field(ge=0, le=10_000)
    old_kw: float = Field(ge=0, le=1_000)
    old_hours: float = Field(ge=0, le=1_000)
    new_price: float = Field(ge=0, le=20_000)
    new_support: float = Field(ge=0, le=10_000)
    new_kw: float = Field(ge=0, le=1_000)
    new_hours: float = Field(ge=0, le=1_000)


def view(d: dict) -> dict:
    verdict, why = rules.verdict(d)
    return d | {"score": rules.score(d), "verdict": verdict, "why": why, "blockers": rules.poc_blockers(d)}


def find(key: str) -> dict:
    for d in deals:
        if d["key"] == key:
            return d
    raise HTTPException(404, "No such account")


def board() -> dict:
    return {"letters": LETTERS, "summary": rules.summary(deals), "deals": [view(d) for d in deals],
            "coaching": rules.coaching(deals)}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/board")
def get_board():
    with lock:
        return board()


@app.post("/api/reset")
def reset():
    with lock:
        deals[:] = seed()
        return board()


@app.post("/api/deals/{key}/evidence")
def evidence(key: str, body: Evidence):
    if body.letter not in LETTERS:
        raise HTTPException(422, "Unknown letter")
    if body.score and not body.note.strip():
        raise HTTPException(422, "A score needs a note saying what the buyer said or did")
    with lock:
        find(key)["evidence"][body.letter] = {"score": body.score, "note": body.note.strip()}
        return board()


@app.post("/api/deals/{key}/criteria")
def criterion(key: str, body: Criterion):
    with lock:
        d = find(key)
        if len(d["criteria"]) >= 6:
            raise HTTPException(409, "Six criteria is the limit for one proof of concept")
        d["criteria"].append(body.model_dump())
        return board()


@app.delete("/api/deals/{key}/criteria/{index}")
def drop_criterion(key: str, index: int):
    with lock:
        d = find(key)
        if not 0 <= index < len(d["criteria"]):
            raise HTTPException(404, "No such criterion")
        d["criteria"].pop(index)
        d["poc_started"] = d["poc_started"] and not rules.poc_blockers(d)
        return board()


@app.post("/api/deals/{key}/weeks")
def weeks(key: str, body: Weeks):
    with lock:
        find(key)["poc_weeks"] = body.weeks
        return board()


@app.post("/api/deals/{key}/start")
def start(key: str):
    with lock:
        d = find(key)
        blockers = rules.poc_blockers(d)
        if blockers:
            raise HTTPException(409, "Proof of concept blocked: " + " ".join(blockers))
        d["poc_started"] = True
        return board()


@app.post("/api/deals/{key}/brief")
def call_brief(key: str, request: Request):
    with lock:
        d = find(key)
        gaps = sorted(LETTERS, key=lambda k: d["evidence"][k]["score"])
        picked = [(LETTERS[k], rules.QUESTIONS[k]) for k in gaps if d["evidence"][k]["score"] < 2][:3]
    if not picked:
        return {"text": "Every item has strong evidence. Ask for the order date.", "source": "Rule", "checked": ""}
    visitor = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "")
    return ai.brief(d, picked, visitor)


@app.post("/api/tco")
def tco(body: Tco):
    return rules.tco(**body.model_dump())
