from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import ai
from .practice import Practice
from .review import META
from .terraform import reference

app = FastAPI(title="Cloud practice deal desk")
state = {"practice": Practice()}
PAGE = Path(__file__).with_name("index.html")


class Design(BaseModel):
    design: str = Field(max_length=20000)


class Assignment(BaseModel):
    skill: str
    name: str = ""


def run(key: str, action) -> dict:
    practice = state["practice"]
    if key not in practice.opportunities:
        raise HTTPException(404, "No such opportunity")
    try:
        action(practice)
    except ValueError as err:
        raise HTTPException(409, str(err)) from err
    return practice.detail(key)


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return PAGE.read_text()


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/board")
def board() -> dict:
    return state["practice"].board()


@app.get("/api/standards")
def standards() -> list:
    return list(META.values())


@app.post("/api/reset")
def reset() -> dict:
    state["practice"] = Practice()
    return state["practice"].board()


@app.get("/api/opportunities/{key}")
def opportunity(key: str) -> dict:
    return run(key, lambda p: None)


@app.put("/api/opportunities/{key}/design")
def put_design(key: str, body: Design) -> dict:
    return run(key, lambda p: p.set_design(key, body.design))


@app.post("/api/opportunities/{key}/reference")
def use_reference(key: str) -> dict:
    return run(key, lambda p: p.set_design(key, reference(p.opportunities[key]["offering"], key)))


@app.post("/api/opportunities/{key}/assign")
def assign(key: str, body: Assignment) -> dict:
    return run(key, lambda p: p.assign(key, body.skill, body.name))


@app.post("/api/opportunities/{key}/summary")
def draft(key: str, request: Request) -> dict:
    def action(p: Practice) -> None:
        d = p.detail(key)
        if d["notReady"]:
            raise ValueError("Finish the review and staffing first")
        opp = p.open(key)
        facts = {"client": d["client"], "need": d["need"], "offering": d["offeringName"], "weeks": d["weeks"],
                 "price": d["price"], "team": sorted(set(opp["team"].values()))}
        opp["summary"] = ai.summary(facts, request.client.host if request.client else "")

    return run(key, action)


@app.post("/api/opportunities/{key}/send")
def send(key: str) -> dict:
    return run(key, lambda p: p.send(key))
