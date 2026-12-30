from datetime import date
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from golive import core

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Practice go-live desk")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class Choice(BaseModel):
    fixes: list[str] = Field(default_factory=list, max_length=20)
    done: list[str] = Field(default_factory=list, max_length=20)
    golive: date | None = None


class Plan(BaseModel):
    practices: dict[str, Choice] = Field(default_factory=dict, max_length=10)


def known(field, values, allowed):
    bad = [v for v in values if v not in allowed]
    if bad:
        raise HTTPException(422, detail=[{"loc": ["body", field], "msg": f"unknown {field}: {bad[0][:40]}"}])


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/plan")
def plan(body: Plan):
    known("practices", body.practices, core.PRACTICES)
    out = []
    for key in core.PRACTICES:
        c = body.practices.get(key, Choice())
        known("fixes", c.fixes, core.CHECKS)
        known("done", c.done, core.CONTROLS)
        a = core.assess(key, set(c.fixes), set(c.done), c.golive)
        a["report"] = core.report(a)
        out.append(a)
    return {"today": core.TODAY.isoformat(), "practices": out}


@app.get("/api/warehouse/{key}.csv", response_class=PlainTextResponse)
def warehouse(key: str, fixes: Annotated[list[str] | None, Query(max_length=20)] = None):
    if key not in core.PRACTICES:
        raise HTTPException(404, "unknown practice")
    fixes = fixes or []
    known("fixes", fixes, core.CHECKS)
    return PlainTextResponse(core.csv_export(key, set(fixes)), headers={"Content-Disposition": f'attachment; filename="{key}-charges.csv"'})
