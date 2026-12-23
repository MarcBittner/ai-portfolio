from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .document import REQUIREMENTS, markdown
from .issues import ISSUES, check
from .model import CONDITIONS, SENSORS, Design, stop_distance
from .release import evaluate, trade_study

app = FastAPI(title="Field autonomy qualification")
INDEX = Path(__file__).parent / "static" / "index.html"


class DesignIn(BaseModel):
    sensors: Literal["camera", "camera_radar", "camera_radar_thermal"] = "camera_radar"
    speed_mph: float = Field(8.0, ge=4, le=12)
    frames: int = Field(3, ge=1, le=6)
    accepted: list[str] = []

    def design(self) -> Design:
        return Design(self.sensors, self.speed_mph, self.frames)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.get("/api/catalog")
def catalog():
    return {"sensors": SENSORS, "conditions": CONDITIONS, "requirements": REQUIREMENTS}


@app.post("/api/evaluate")
def post_evaluate(body: DesignIn):
    design = body.design()
    return {
        **evaluate(design),
        "stop_distance_m": round(stop_distance(design.speed_mph, design.frames), 1),
        "issues": [{**check(i, design), "accepted": i["id"] in body.accepted} for i in ISSUES],
    }


@app.get("/api/trade-study")
def get_trade_study():
    return trade_study()


@app.get("/api/plan.md", response_class=PlainTextResponse)
def plan(
    sensors: Literal["camera", "camera_radar", "camera_radar_thermal"] = "camera_radar",
    speed_mph: float = Query(8.0, ge=4, le=12),
    frames: int = Query(3, ge=1, le=6),
    accepted: str = "",
):
    return PlainTextResponse(
        markdown(Design(sensors, speed_mph, frames), accepted.split(",")),
        headers={"Content-Disposition": 'attachment; filename="obstacle-stop-plan.md"'},
    )
