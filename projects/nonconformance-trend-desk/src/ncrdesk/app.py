from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .analysis import Desk

STATIC = Path(__file__).parent / "static"
desk = Desk()
app = FastAPI(title="Nonconformance trend desk")


class Finding(BaseModel):
    text: str = Field(min_length=3, max_length=600)


def found(value):
    if value is None:
        raise HTTPException(404, "No such issue")
    return value


@app.get("/health")
def health():
    return {"status": "ok", "records": len(desk.ncr)}


@app.get("/api/overview")
def overview():
    return {"chart": desk.chart(), "issues": desk.issues(), "checks": desk.checks()}


@app.get("/api/issues/{group}")
def issue(group: int):
    return found(desk.issue(group))


@app.get("/api/issues/{group}/report", response_class=PlainTextResponse)
def report(group: int):
    return found(desk.report(group))


@app.post("/api/similar")
def similar(finding: Finding):
    return desk.similar(finding.text)


@app.get("/api/export.csv")
def export():
    return PlainTextResponse(desk.export_csv(), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=nonconformances.csv",
                                      "Cache-Control": "private, no-store"})


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
