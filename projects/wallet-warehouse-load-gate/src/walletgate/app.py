import csv
import io
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import recovery
from .warehouse import CHECKS, Warehouse

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Wallet warehouse load gate")
wh = Warehouse()


class Drill(BaseModel):
    minute: int = Field(ge=0, lt=1440)
    intervals: dict[str, int] = {}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    return wh.state()


@app.post("/api/load")
def load():
    wh.load()
    return wh.state()


@app.post("/api/fix/{check}")
def fix(check: str):
    if check not in CHECKS:
        raise HTTPException(404, "Unknown check.")
    try:
        wh.fix(check)
    except ValueError as e:
        raise HTTPException(409, str(e)) from e
    return wh.state()


@app.post("/api/reset")
def reset():
    wh.reset()
    return wh.state()


@app.get("/api/report")
def report():
    return wh.report()


@app.get("/api/report.csv")
def report_csv():
    data = wh.report()
    if not data["released"]:
        raise HTTPException(409, "The report is held until every load check passes.")
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(data["rows"][0]))
    writer.writeheader()
    writer.writerows(data["rows"])
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=partner-report.csv"})


@app.post("/api/drill")
def drill(body: Drill):
    if any(not 1 <= v <= 1440 for v in body.intervals.values()):
        raise HTTPException(422, "A backup interval is between 1 and 1440 minutes.")
    return recovery.drill(body.minute, body.intervals)


app.mount("/static", StaticFiles(directory=STATIC), name="static")
