from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .core import Desk, Refused

STATIC = Path(__file__).parent / "static"


class Decision(BaseModel):
    decision: str = Field(pattern="^(keep|remove)$")
    note: str = Field(default="", max_length=200)


class Plan(BaseModel):
    plan: str = Field(default="", max_length=200)


def create_app() -> FastAPI:
    app = FastAPI(title="Two-program access desk")
    desk = Desk()

    @app.exception_handler(Refused)
    async def refused(_: Request, exc: Refused):
        return JSONResponse({"detail": str(exc)}, status_code=409)

    @app.exception_handler(KeyError)
    async def missing(_: Request, exc: KeyError):
        return JSONResponse({"detail": "Not found"}, status_code=404)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/state")
    def state():
        return {
            "summary": desk.summary(),
            "access": desk.access_rows(),
            "controls": desk.controls(),
            "leavers": [p for p in desk.people.values() if p["status"] == "leaving"],
            "log": list(reversed(desk.log)),
        }

    @app.post("/api/reset")
    def reset():
        desk.reset()
        return state()

    @app.post("/api/access/{account_id}")
    def decide(account_id: str, body: Decision):
        desk.decide(account_id, body.decision, body.note)
        return state()

    @app.post("/api/offboard/{person_id}")
    def offboard(person_id: str):
        steps = desk.offboard(person_id)
        return {"steps": steps, **state()}

    @app.post("/api/findings/{control_id}")
    def open_finding(control_id: str, body: Plan):
        desk.open_finding(control_id, body.plan)
        return state()

    @app.post("/api/findings/{control_id}/verify")
    def verify(control_id: str):
        if control_id not in desk.findings:
            raise HTTPException(404, "No finding for this control")
        desk.verify_finding(control_id)
        return state()

    @app.get("/api/pack/{side}")
    def pack(side: str):
        return JSONResponse(desk.pack(side),
                            headers={"Content-Disposition": f'attachment; filename="soc2-{side.lower()}.json"'})

    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    return app


app = create_app()
