"""Serves the page, its one data file and one county as JSON. Keeps nothing a visitor sends."""
import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .rules import YEARS, peak

DATA = Path(__file__).parent / "data" / "atlas.json"
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))


def load():
    atlas = json.loads(DATA.read_text())
    states = atlas["states"]
    return {c[0]: (c[1], states[c[2]], c[3], c[4]) for c in atlas["counties"]}


COUNTIES = load()
app = FastAPI(title="When did your county have the most people?", openapi_url=None)
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=6)


@app.get("/health")
def health():
    return {"status": "ok", "counties": len(COUNTIES)}


@app.get("/api/county/{fips}")
def county(fips: str):
    if not (len(fips) == 5 and fips.isascii() and fips.isdigit()):
        raise HTTPException(422, "A county code is five digits.")
    if fips not in COUNTIES:
        raise HTTPException(404, "No county has that code.")
    name, state, counts, since = COUNTIES[fips]
    top = peak(counts)
    return {
        "fips": fips,
        "name": name,
        "state": state,
        "largest": {"census": top, "people": counts[YEARS.index(top)]},
        "now": counts[-1],
        "counts": dict(zip(map(str, YEARS), counts)),
        "bordersSince": since,
    }


@app.get("/atlas.json")
def atlas():
    return FileResponse(DATA, media_type="application/json", headers={"cache-control": "no-cache"})


if (WEB / "index.html").exists():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
