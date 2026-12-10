from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import hunt, narrate
from .world import BY_ID, USERS

app = FastAPI(title="behavior-graph-hunt-agent")
INDEX = Path(__file__).parent / "static" / "index.html"


class HuntRequest(BaseModel):
    hypothesis: str = Field(max_length=300)
    accepted: list[str] = Field(default_factory=list, max_length=len(USERS))


class UserRequest(HuntRequest):
    user: str = Field(max_length=40)


def _resolve(text: str) -> str:
    key = text if text in hunt.HYPOTHESES else hunt.match_hypothesis(text)
    if not key:
        raise HTTPException(422, "No hunt matches that yet. Try wording it around data collection, sign-in location or data volume.")
    return key


def _finding(req: UserRequest) -> dict:
    result = hunt.run(_resolve(req.hypothesis), frozenset(req.accepted))
    found = next((f for f in result["findings"] if f["user"] == req.user), None)
    if not found:
        raise HTTPException(404, "Nothing abnormal for that person under this hypothesis.")
    return found


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/api/hypotheses")
def hypotheses():
    return [{"id": k, "title": v["title"]} for k, v in hunt.HYPOTHESES.items()]


@app.post("/api/hunt")
def run_hunt(req: HuntRequest):
    return hunt.run(_resolve(req.hypothesis), frozenset(req.accepted))


@app.post("/api/finding")
def finding(req: UserRequest):
    found = _finding(req)
    ids = list(dict.fromkeys(i for s in found["signals"] for i in s["events"]))
    return {"finding": found, "graph": hunt.graph_for(req.user, frozenset(req.accepted)), "events": [BY_ID[i].dict() for i in sorted(ids)]}


@app.post("/api/explain")
def explain(req: UserRequest, x_visitor_id: str = Header(default="", max_length=64)):
    return narrate.explain(_finding(req), x_visitor_id)


@app.post("/api/detection")
def detection(req: UserRequest):
    found = _finding(req)
    if found["verdict"] != "hunt lead":
        raise HTTPException(409, "Only a hunt lead becomes a detection.")
    return {"rule": hunt.detection(found), "backtest": hunt.backtest()}
