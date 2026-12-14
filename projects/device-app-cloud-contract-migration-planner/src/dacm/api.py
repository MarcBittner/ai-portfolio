from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from dacm import __version__
from dacm.sim import HORIZON, Plan, best_plan, simulate

HERE = Path(__file__).parent
app = FastAPI(title="device-app-cloud-contract-migration-planner", version=__version__)


class PlanIn(BaseModel):
    write_week: int = Field(default=4, ge=1, le=HORIZON)
    contract_week: int = Field(default=4, ge=1, le=HORIZON)
    adapter: bool = False
    ota_floor_week: int = Field(default=0, ge=0, le=HORIZON)
    app_floor_week: int = Field(default=0, ge=0, le=HORIZON)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.post("/api/simulate")
def run(b: PlanIn) -> dict:
    return simulate(Plan(**b.model_dump()))


@app.get("/api/plan")
def plan() -> dict:
    return best_plan()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")
