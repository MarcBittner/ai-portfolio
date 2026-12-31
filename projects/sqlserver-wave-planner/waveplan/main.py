import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# sqlglot is installed beside the app in the image; in a normal install it is already importable.
sys.path.append(str(HERE.parent / "vendor"))

from fastapi import FastAPI, HTTPException, Query  # noqa: E402
from fastapi.responses import FileResponse  # noqa: E402

from .analyze import CONVERTED_DAYS, HARD, MONEY_DAYS, WRAPPER_DAYS, analyze  # noqa: E402
from .plan import make_plan, week_choices  # noqa: E402

OBJECTS = analyze()
BY_NAME = {o["name"]: o for o in OBJECTS}
app = FastAPI(title="SQL Server to Databricks wave planner", docs_url=None, redoc_url=None)


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/")
def page():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/health")
def health():
    return {"ok": True, "objects": len(OBJECTS)}


@app.get("/api/setup")
def setup():
    return {
        "weeks": [d.isoformat() for d in week_choices()],
        "effort": [["Table or view the converter rewrote: check and test it", CONVERTED_DAYS],
                   ["Add for a money column to widen", MONEY_DAYS],
                   ["Stored program: write the part around the statements", WRAPPER_DAYS]]
        + [[f"Add for: {text.split('.')[0]}", days] for _, _, days, text in HARD],
    }


@app.get("/api/plan")
def plan(engineers: int = Query(2, ge=1, le=6), off: str = Query("", max_length=10)):
    weeks = {d.isoformat(): d for d in week_choices()}
    if off and off not in weeks:
        raise HTTPException(422, "off: pick one of the listed weeks")
    return make_plan(OBJECTS, engineers, weeks.get(off))


@app.get("/api/object/{name}")
def one(name: str):
    o = BY_NAME.get(name[:60])
    if not o:
        raise HTTPException(404, "name: no such object")
    needed_by = sorted(x["name"] for x in OBJECTS if o["name"] in x["needs"])
    return {k: o[k] for k in ("name", "kind", "status", "why", "sql", "new_sql", "days", "needs")} | {"needed_by": needed_by}
