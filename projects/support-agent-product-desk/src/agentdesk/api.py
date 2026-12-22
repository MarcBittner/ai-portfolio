import copy
import pathlib
import threading

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, engine

STATIC = pathlib.Path(__file__).parent / "static"


class Desk:
    """One shared, in-memory workspace; restarting or Reset restores the sample data."""

    def __init__(self):
        self.lock = threading.Lock()
        self.db = engine.ticket_db()
        self.reset()

    def reset(self):
        self.live: list[str] = []
        self.cases = list(data.CASES)
        self.reviews: dict[str, dict] = {}
        self.items = copy.deepcopy(data.ROADMAP)

    def item(self, item_id):
        for i in self.items:
            if i["id"] == item_id:
                return i
        raise HTTPException(404, "No such roadmap item")


desk = Desk()
app = FastAPI(title="Support agent product desk")


class Scores(BaseModel):
    correct: int = Field(ge=0, le=1)
    action: int = Field(ge=0, le=1)
    handoff: int = Field(ge=0, le=1)
    next_step: int = Field(ge=0, le=1)


class Change(BaseModel):
    rules: list[str]


class Move(BaseModel):
    stage: str


def check_rules(rules):
    unknown = set(rules) - set(data.RULES)
    if unknown:
        raise HTTPException(422, f"Unknown rule: {', '.join(sorted(unknown))}")
    return rules


def conversation(cid):
    for c in data.CONVERSATIONS:
        if c["id"] == cid:
            return c
    raise HTTPException(404, "No such conversation")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/app.js")
def script():
    return FileResponse(STATIC / "app.js", media_type="text/javascript")


@app.get("/api/state")
def state():
    return {
        "criteria": data.CRITERIA, "owners": data.OWNERS, "stages": data.STAGES, "topics": data.TOPICS,
        "rules": [{"id": k, "kind": v[0], "label": v[1], "note": v[2]} for k, v in data.RULES.items()],
        "conversations": [{k: c[k] for k in ("id", "channel", "topic", "csat", "lines")} for c in data.CONVERSATIONS],
        "reviews": desk.reviews, "live": desk.live, "case_ids": [c[0] for c in desk.cases],
        "case_sources": [c[5] for c in desk.cases if c[5]],
    }


@app.post("/api/reset")
def reset():
    with desk.lock:
        desk.reset()
    return {"status": "reset"}


@app.post("/api/review/{cid}")
def review(cid: str, scores: Scores):
    conversation(cid)
    result = engine.calibrate(cid, scores.model_dump())
    with desk.lock:
        desk.reviews[cid] = result
    return result


@app.post("/api/case/{cid}")
def add_case(cid: str):
    """Turn a broken conversation into a test case that runs before every change."""
    conv = conversation(cid)
    with desk.lock:
        if any(c[5] == cid for c in desk.cases):
            raise HTTPException(409, "This conversation is already a test case")
        if conv["topic"] != "render_stuck":
            raise HTTPException(409, "No expected behaviour is written for this conversation")
        desk.cases.append((f"T-{len(desk.cases) + 1:02d}", conv["topic"], conv["lines"][0][1], "handoff", True, cid))
    return {"cases": len(desk.cases)}


@app.post("/api/test")
def test(change: Change):
    result = engine.run_tests(desk.cases, desk.live, check_rules(change.rules))
    topics = {c[0]: c[1] for c in desk.cases}
    for row in result["rows"]:
        row["note"] = engine.handoff_note(row, topics[row["id"]]) if row["handoff"] else None
    return result


@app.post("/api/publish")
def publish(change: Change):
    with desk.lock:
        result = engine.run_tests(desk.cases, desk.live, check_rules(change.rules))
        if not result["publishable"]:
            raise HTTPException(409, result["verdict"])
        desk.live = sorted(set(change.rules))
    return {"live": desk.live, "verdict": result["verdict"]}


@app.get("/api/roadmap")
def get_roadmap(volume: int = 3, impact: int = 4, revenue: int = 3):
    weights = {"volume": max(volume, 0), "impact": max(impact, 0), "revenue": max(revenue, 0)}
    return engine.roadmap(desk.db, weights, desk.items)


@app.post("/api/roadmap/{item_id}/stage")
def move(item_id: str, body: Move):
    if body.stage not in [*data.STAGES, "Declined"]:
        raise HTTPException(422, "Unknown stage")
    with desk.lock:
        item = desk.item(item_id)
        if body.stage == "Shipped" and item["rule"] and item["rule"] not in desk.live:
            raise HTTPException(409, "Not shipped yet: its change has not passed the tests and been published.")
        if body.stage == "Shipped" and not item["owners"]:
            raise HTTPException(409, "No owners are assigned.")
        item["stage"] = body.stage
    return item


@app.get("/api/roadmap/{item_id}/brief")
def brief(item_id: str):
    item = desk.item(item_id)
    if not item["topic"]:
        raise HTTPException(409, "No tickets ask for this, so there is nothing to bring to Product.")
    return engine.product_brief(item)


@app.get("/api/weekly")
def weekly():
    with desk.lock:
        report = engine.weekly_report(desk.db)
    report["shipped"] = [i["title"] for i in desk.items if i["stage"] == "Shipped"]
    return report
