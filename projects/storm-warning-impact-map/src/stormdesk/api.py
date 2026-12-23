import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import analysis, db
from . import scenario as sc

Hazard = Literal["flood", "storm"]


class Area(BaseModel):
    hazard: Hazard
    ring: list[tuple[float, float]] = Field(min_length=3, max_length=200)


class NewWarning(Area):
    minutes: Literal[30, 45, 60, 120] = 60


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init()
    yield


app = FastAPI(title="Storm warning impact map", lifespan=lifespan)


@app.exception_handler(analysis.BadArea)
def bad_area(_, exc: analysis.BadArea):
    return JSONResponse({"detail": str(exc)}, status_code=422)


def current_step(conn) -> int:
    return conn.execute("SELECT step FROM clock").fetchone()["step"]


def geojson(conn, sql: str) -> list[dict]:
    rows = conn.execute(sql).fetchall()
    return [{**r, "geom": json.loads(r["geom"])} for r in rows]


def state(conn) -> dict:
    step = current_step(conn)
    gauges = geojson(conn, "SELECT id, name, action_ft, flood_ft, ST_AsGeoJSON(geom) AS geom "
                           "FROM gauges ORDER BY river_order")
    for g in gauges:
        series = conn.execute("SELECT step, stage_ft, rain_in FROM readings WHERE gauge_id = %s ORDER BY step",
                              (g["id"],)).fetchall()
        g["series"] = [{"time": sc.clock(r["step"]), "stage": round(r["stage_ft"], 1),
                        "rain": round(r["rain_in"], 1)} for r in series]
        g["stage"] = g["series"][-1]["stage"]
        g["status"] = "flood" if g["stage"] >= g["flood_ft"] else "action" if g["stage"] >= g["action_ft"] else "normal"
    cell = conn.execute("SELECT gust_mph, heading_deg, speed_mph, ST_X(geom) AS lon, ST_Y(geom) AS lat "
                        "FROM cell WHERE step = %s", (step,)).fetchone()
    rejected = conn.execute("SELECT step, source, reason FROM rejected ORDER BY id DESC").fetchall()
    return {
        "time": sc.clock(step), "step": step, "last_step": sc.LAST_STEP,
        "counties": geojson(conn, "SELECT name, population, ST_AsGeoJSON(geom) AS geom FROM counties ORDER BY name"),
        "river": geojson(conn, "SELECT name, ST_AsGeoJSON(geom) AS geom FROM rivers")[0],
        "sites": geojson(conn, "SELECT name, kind, ST_AsGeoJSON(geom) AS geom FROM sites ORDER BY name"),
        "gauges": gauges, "cell": cell, "warnings": analysis.warnings(conn, step),
        "rejected": [{"time": sc.clock(r["step"]), "source": r["source"], "reason": r["reason"]} for r in rejected],
    }


@app.get("/health")
def health():
    with db.connect() as conn:
        row = conn.execute("SELECT postgis_lib_version() AS v").fetchone()
    return {"ok": True, "postgis": row["v"]}


@app.get("/api/state")
def get_state():
    with db.LOCK, db.connect() as conn:
        return state(conn)


@app.post("/api/reset")
def reset():
    db.reset()
    return get_state()


@app.post("/api/feed/next")
def feed_next():
    with db.LOCK, db.connect() as conn:
        step = current_step(conn)
        if step >= sc.LAST_STEP:
            raise HTTPException(409, "The sample afternoon has ended. Press Reset sample data.")
        db.ingest(conn, step + 1)
        conn.execute("UPDATE clock SET step = %s", (step + 1,))
        return state(conn)


@app.get("/api/suggest")
def suggest(hazard: Hazard):
    with db.LOCK, db.connect() as conn:
        return analysis.suggest(conn, hazard, current_step(conn))


@app.post("/api/impact")
def impact(area: Area):
    with db.LOCK, db.connect() as conn:
        return analysis.impact(conn, area.hazard, area.ring, current_step(conn))


@app.post("/api/warnings", status_code=201)
def issue(w: NewWarning):
    with db.LOCK, db.connect() as conn:
        step = current_step(conn)
        wkt, _ = analysis.validate(conn, w.ring)
        clash = analysis.overlap(conn, w.hazard, wkt, step)
        if clash:
            raise HTTPException(409, f"Warning {clash['id']} is active and already covers "
                                     f"{clash['share']:.0%} of this area. Cancel it first.")
        if conn.execute("SELECT count(*) AS n FROM warnings").fetchone()["n"] >= 40:
            raise HTTPException(409, "Too many warnings in the shared demo. Press Reset sample data.")
        conn.execute("INSERT INTO warnings (hazard, issued_step, expires_step, geom) "
                     "VALUES (%s, %s, %s, ST_GeomFromText(%s, 4326))",
                     (w.hazard, step, step + w.minutes // sc.STEP_MINUTES, wkt))
        return state(conn)


@app.post("/api/warnings/{warning_id}/cancel")
def cancel(warning_id: int):
    with db.LOCK, db.connect() as conn:
        done = conn.execute("UPDATE warnings SET cancelled = true WHERE id = %s AND NOT cancelled", (warning_id,))
        if done.rowcount == 0:
            raise HTTPException(404, "No active warning with that number.")
        return state(conn)


@app.get("/api/warnings.geojson")
def warnings_geojson():
    """Active warnings as a GeoJSON feed for other map clients (ArcGIS, QGIS, Leaflet)."""
    with db.LOCK, db.connect() as conn:
        active = [w for w in analysis.warnings(conn, current_step(conn)) if w["status"] == "active"]
    return JSONResponse(media_type="application/geo+json", content={"type": "FeatureCollection", "features": [
        {"type": "Feature", "id": w["id"], "geometry": {"type": "Polygon", "coordinates": [w["ring"]]},
         "properties": {k: w[k] for k in ("hazard", "issued", "expires", "people", "counties")}}
        for w in active]})


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
