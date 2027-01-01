"""No state: the visitor's only change is a number in the address, so two visitors never see each other's."""

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from relcal.excel import workbook
from relcal.model import SAMPLE, load
from relcal.report import overview, report

STATIC = Path(__file__).parent / "static"
INPUT_FILES = ("jira_releases.csv", "change_request.csv")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

app = FastAPI(title="Late change release calendar", docs_url=None, redoc_url=None, openapi_url=None)
CALENDAR = load()
Late = Query(2, ge=0, le=4, description="weeks the shared change is late")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/calendar")
def current(late: int = Late):
    return overview(CALENDAR, late)


@app.get("/api/plan")
def planned(late: int = Late):
    return report(CALENDAR, late)


@app.get("/api/plan.xlsx")
def excel(late: int = Late):
    return Response(workbook(report(CALENDAR, late)), media_type=XLSX,
                    headers={"Content-Disposition": f'attachment; filename="release-calendar-{late}-weeks-late.xlsx"'})


@app.get("/api/comparison")
def comparison():
    return json.loads((SAMPLE / "comparison.json").read_text())


@app.get("/files/{name}")
def input_file(name: str):
    if name not in INPUT_FILES:
        raise HTTPException(404, "No such file.")
    return FileResponse(SAMPLE / name, media_type="text/csv", filename=name)


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
