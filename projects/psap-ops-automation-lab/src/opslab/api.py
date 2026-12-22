import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent, model
from .data import CATEGORIES, TICKETS, WEEKS

app = FastAPI(title="911 operations automation lab")
SHIPPED: list[dict] = []


class Experiment(BaseModel):
    targets: list[str] = Field(min_length=1, max_length=len(CATEGORIES))
    guards: list[str] = Field(default=[], max_length=len(agent.GUARDS))
    goal_hours: float = Field(default=5, ge=0, le=200)


def run(e: Experiment) -> dict:
    if set(e.targets) - set(CATEGORIES) or set(e.guards) - set(agent.GUARDS):
        raise HTTPException(422, "Unknown target or guard")
    return agent.shadow_run(e.targets, set(e.guards), e.goal_hours)


@app.get("/health")
def health() -> dict:
    return {"ok": True, "tickets": len(TICKETS)}


@app.get("/api/backlog")
def backlog() -> dict:
    return {"weeks": WEEKS, "total": len(TICKETS), "categories": agent.backlog(), "guards": agent.GUARDS}


@app.post("/api/run")
def shadow(e: Experiment) -> dict:
    return run(e)


@app.get("/api/shipped")
def shipped() -> list[dict]:
    return SHIPPED


@app.post("/api/ship")
def ship(e: Experiment) -> list[dict]:
    result = run(e)
    if not result["ship"]:
        failed = ", ".join(c["name"].lower() for c in result["checks"] if not c["ok"])
        raise HTTPException(409, f"Not shipped. Failed: {failed}")
    entry = {"week": len(SHIPPED) + 1, "targets": [CATEGORIES[k][0] for k in e.targets],
             "hours_saved": result["hours_saved"], "summary": agent.summary(e.targets, result)}
    if not SHIPPED or SHIPPED[-1]["summary"] != entry["summary"]:
        SHIPPED.append(entry)
        del SHIPPED[20:]
    return SHIPPED


@app.post("/api/reset")
def reset() -> list[dict]:
    SHIPPED.clear()
    return SHIPPED


@app.post("/api/tickets/{ticket_id}/model")
def ask_model(ticket_id: str, request: Request) -> dict:
    if ticket_id not in {t["id"] for t in TICKETS}:
        raise HTTPException(404, "No such ticket")
    return model.ask(ticket_id, request.client.host if request.client else "")


DIST = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(DIST / "index.html")
