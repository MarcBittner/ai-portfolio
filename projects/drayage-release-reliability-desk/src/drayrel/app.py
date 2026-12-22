from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .core import Desk, Refused

STATIC = Path(__file__).parent / "static"
desk = Desk()
app = FastAPI(title="Drayage release and reliability desk")


class Note(BaseModel):
    note: str = Field(max_length=300)


class Drill(BaseModel):
    replica_lag_s: int = Field(ge=0, le=3600)
    standby_warm: bool


@app.exception_handler(Refused)
def refused(_, exc):
    return JSONResponse({"detail": str(exc)}, status_code=409)


def act(fn, *args):
    try:
        fn(*args)
    except KeyError as exc:
        raise HTTPException(404, f"unknown id {exc.args[0]}") from None
    return desk.state()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/state")
def state():
    return desk.state()


@app.post("/api/reset")
def reset():
    return act(desk.reset)


@app.post("/api/releases/{release_id}/check")
def check(release_id: str):
    return act(desk.check, release_id)


@app.post("/api/releases/{release_id}/deploy")
def deploy(release_id: str):
    return act(desk.deploy, release_id)


@app.post("/api/incidents/{incident_id}/close")
def close(incident_id: str, body: Note):
    return act(desk.close_incident, incident_id, body.note)


@app.post("/api/drill")
def drill(body: Drill):
    return act(desk.run_drill, body.replica_lag_s, body.standby_warm)


@app.get("/api/evidence")
def evidence():
    return JSONResponse(desk.state()["evidence"],
                        headers={"Content-Disposition": "attachment; filename=audit-evidence.json"})


@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    lines = []
    for s in desk.state()["services"]:
        tag = f'{{service="{s["name"]}"}}'
        lines += [f"slo_burn_rate_1h{tag} {s['burn_1h']:.4f}", f"slo_burn_rate_6h{tag} {s['burn_6h']:.4f}",
                  f"slo_error_budget_remaining_ratio{tag} {s['budget_left']:.4f}"]
    return "\n".join(lines) + "\n"


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
