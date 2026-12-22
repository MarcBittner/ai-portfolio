import copy
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import ai, data, rules

app = FastAPI(title="Hosting operations review")
STATIC = Path(__file__).parent / "static"


def fresh() -> dict:
    return {"changes": copy.deepcopy(data.CHANGES), "taken": set()}


state = fresh()


class Rollback(BaseModel):
    rollback: str = Field(max_length=200)


def find(rows: list[dict], key: str) -> dict:
    for row in rows:
        if row["id"] == key:
            return row
    raise HTTPException(404, "Not found")


def overview() -> dict:
    services = [rules.service_view(s) for s in data.SERVICES]
    changes = [rules.change_view(c, find(data.SERVICES, c["service"])) for c in state["changes"]]
    incidents = [{**i, "service_name": find(data.SERVICES, i["service"])["name"]} for i in data.INCIDENTS]
    return {"services": services, "changes": changes, "incidents": incidents,
            "spend": rules.money(data.SPEND, data.SAVINGS, state["taken"])}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/overview")
def get_overview() -> dict:
    return overview()


@app.get("/api/services/{service_id}/alarms")
def get_alarms(service_id: str) -> dict:
    s = find(data.SERVICES, service_id)
    return {"service": s["name"], "terraform": rules.alarms(s)}


@app.put("/api/changes/{change_id}/rollback")
def put_rollback(change_id: str, body: Rollback) -> dict:
    change = find(state["changes"], change_id)
    if change["status"] != "waiting":
        raise HTTPException(409, "Only a waiting change can be edited")
    change["rollback"] = body.rollback.strip()
    return overview()


@app.post("/api/changes/{change_id}/approve")
def approve(change_id: str) -> dict:
    change = find(state["changes"], change_id)
    if change["status"] != "waiting":
        raise HTTPException(409, "This change is not waiting for approval")
    blockers = rules.change_view(change, find(data.SERVICES, change["service"]))["blockers"]
    if blockers:
        raise HTTPException(409, ". ".join(blockers))
    change["status"] = "approved"
    return overview()


@app.post("/api/incidents/{incident_id}/update")
def draft_update(incident_id: str) -> dict:
    incident = find(data.INCIDENTS, incident_id)
    return ai.status_update(incident, find(data.SERVICES, incident["service"])["name"])


@app.post("/api/savings/{saving_id}")
def take_saving(saving_id: str) -> dict:
    find(data.SAVINGS, saving_id)
    state["taken"] ^= {saving_id}
    return overview()


@app.post("/api/reset")
def reset() -> dict:
    state.update(fresh())
    return overview()
