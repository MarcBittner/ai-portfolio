from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai, core
from .boolean import BadQuery
from .data import MESSAGE_TEST, POOL, REQS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="ML talent sourcing desk")
BY_ID = {p["id"]: p for p in POOL}


class Query(BaseModel):
    req: str
    query: str = Field(max_length=600)


class Arm(BaseModel):
    sent: int = Field(ge=1, le=100000)
    replies: int = Field(ge=0, le=100000)


class Test(BaseModel):
    A: Arm
    B: Arm


def known(req_id: str) -> str:
    if req_id not in REQS:
        raise HTTPException(404, "No such role")
    return req_id


def person(candidate_id: str) -> dict:
    if candidate_id not in BY_ID:
        raise HTTPException(404, "No such candidate")
    return BY_ID[candidate_id]


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/reqs")
def reqs():
    return {"reqs": [{"id": k, "title": r["title"], "team": r["team"], "min_years": r["min_years"],
                      "musts": [m["label"] for m in r["musts"]], **core.search_strings(k)} for k, r in REQS.items()],
            "message_test": MESSAGE_TEST}


@app.post("/api/search")
def search(q: Query):
    try:
        return core.search(known(q.req), q.query)
    except BadQuery as e:
        raise HTTPException(422, str(e))


@app.get("/api/map/{req_id}")
def market_map(req_id: str):
    return core.market_map(known(req_id))


@app.get("/api/funnel/{req_id}")
def funnel(req_id: str):
    return core.funnel(known(req_id))


@app.post("/api/test")
def message_test(t: Test):
    if t.A.replies > t.A.sent or t.B.replies > t.B.sent:
        raise HTTPException(422, "Replies cannot be more than messages sent")
    return core.message_test(t.A.sent, t.A.replies, t.B.sent, t.B.replies)


@app.get("/api/brief/{req_id}/{candidate_id}")
def brief(req_id: str, candidate_id: str):
    p, rows = person(candidate_id), core.meets(person(candidate_id), known(req_id))
    gaps = [r for r in rows if not r["met"]]
    return {"name": p["name"], "headline": p["headline"], "segment": p["segment"], "place": p["place"],
            "role": REQS[req_id]["title"], "rows": rows, "ready": not gaps,
            "ask": [f"Ask about {g['label'].lower()}: nothing public shows it." for g in gaps]}


@app.post("/api/outreach/{req_id}/{candidate_id}")
def outreach(req_id: str, candidate_id: str, request: Request):
    p, req = person(candidate_id), REQS[known(req_id)]
    words = [t.lower() for m in req["musts"] for t in m["terms"]]
    titles = sorted((w["title"] for w in p["work"]), key=lambda t: -sum(w in t.lower() for w in words))
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return ai.draft(p["name"].split()[0], titles[0] if titles else "", req["title"], req["team"], visitor)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
