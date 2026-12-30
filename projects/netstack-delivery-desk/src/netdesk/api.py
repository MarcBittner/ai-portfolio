from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from netdesk import plan

app = FastAPI(title="Netstack delivery desk")
STATIC = Path(__file__).parent / "static"


class Item(BaseModel):
    id: str = Field(min_length=1, max_length=20)
    title: str = Field(max_length=120)
    objective: str = Field(default="", max_length=80)
    owner: str = Field(default="", max_length=40)
    days: float = Field(gt=0, le=200)
    due: int = Field(ge=1, le=26)
    depends: list[str] = Field(default=[], max_length=10)
    kind: str = Field(default="roadmap", pattern="^(roadmap|debt|production)$")


class Request(BaseModel):
    items: list[Item] | None = Field(default=None, max_length=60)
    csv: str | None = Field(default=None, max_length=8000)
    load: dict[str, float] = {}
    deferred: list[str] = Field(default=[], max_length=60)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


@app.post("/api/plan")
def make_plan(req: Request):
    try:
        if req.csv is not None:
            items = [Item(**i).model_dump() for i in plan.from_csv(req.csv)]
        elif req.items is not None:
            items = [i.model_dump() for i in req.items]
        else:
            items = plan.sample()
        load = req.load if req.items is not None or req.csv is not None or req.load else plan.SAMPLE_LOAD
        return plan.forecast(items, load=load, deferred=req.deferred) | {"load": load}
    except ValueError as e:
        raise HTTPException(422, str(e).split("\n")[0] if not hasattr(e, "errors") else "; ".join(f"{x['loc'][-1]}: {x['msg']}" for x in e.errors())) from e
