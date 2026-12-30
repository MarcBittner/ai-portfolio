from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Query
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from desk import domain

app = FastAPI(title="Doctor engagement: agent action desk")
STATIC = Path(__file__).parent / "static"


class Request(BaseModel):
    hcp: Literal[tuple(domain.HCPS)]
    action: Literal[tuple(domain.ACTIONS)]
    territory: Literal["North", "South"] = "North"
    text: str = Field("", max_length=500)
    material: Literal[tuple(domain.MATERIALS)] = "dosing"
    quantity: int = Field(1, ge=1, le=20)


class Design(BaseModel):
    off: list[Literal[tuple(domain.RULE)]] = []


class Decide(Request, Design):
    pass


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/data")
def data():
    return {"hcps": domain.HCPS, "actions": domain.ACTIONS, "materials": domain.MATERIALS, "rules": domain.RULES,
            "situations": domain.SITUATIONS, "today": domain.TODAY.isoformat(), "limit": domain.SAMPLE_LIMIT}


@app.post("/api/decide")
def decide(r: Decide):
    return domain.decide(r.model_dump(exclude={"off"}), set(r.off))


@app.post("/api/run")
def run(d: Design):
    return domain.run(set(d.off))


@app.get("/api/sheet", response_class=PlainTextResponse)
def sheet(off: Annotated[list[str] | None, Query()] = None):
    return PlainTextResponse(domain.sheet(set(off or [])), headers={"Content-Disposition": 'attachment; filename="design-sheet.md"'})


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
