from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse

from . import data, model, report

app = FastAPI(title="Model check desk", docs_url=None, redoc_url=None)
STATIC = Path(__file__).parent / "static"


def _report(project: str, version: str, include: str):
    if project not in data.PROJECTS or version not in model.VERSIONS:
        raise HTTPException(422, "unknown project or model version")
    parts = [p for p in include.split(",") if p]
    if not all(p.isascii() and p.isdigit() for p in parts):
        raise HTTPException(422, "include must be row numbers separated by commas")
    return report.report(project, version, {int(p) for p in parts})


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/options")
def options():
    return {"projects": data.PROJECTS, "versions": model.VERSIONS, "rules_sql": data.RULES_SQL.strip()}


@app.get("/api/report")
def get_report(project: str = "a", version: str = "v2", include: str = Query("", max_length=200)):
    return _report(project, version, include)


@app.get("/api/summary")
def get_summary(project: str = "a", version: str = "v2", include: str = Query("", max_length=200)):
    text = report.summary(_report(project, version, include))
    name = f"summary-project-{project}-{version}.txt"
    return PlainTextResponse(text, headers={"Content-Disposition": f'attachment; filename="{name}"'})
