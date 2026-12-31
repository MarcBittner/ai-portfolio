from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from . import report
from .network import build

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="One ticket for a fiber cut", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def index():
    count = report.run(report.FIRST_CUT)["alarms"]
    return (STATIC / "index.html").read_text().replace("{{COUNT}}", str(count)).replace("{{FIRST}}", report.FIRST_CUT)


@app.get("/api/map")
def network_map():
    return report.map_data()


@app.get("/api/run")
def run(cut: str = Query(report.FIRST_CUT, max_length=4), drop: str = Query("", max_length=4)):
    inv = build()
    if cut not in inv.sections:
        raise HTTPException(404, "There is no such cable section in this network.")
    if drop and drop not in inv.links:
        raise HTTPException(404, "There is no such connection in the records.")
    return report.run(cut, drop or None)


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return FileResponse(STATIC / "favicon.svg", media_type="image/svg+xml")
