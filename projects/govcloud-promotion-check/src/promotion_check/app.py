import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import __version__, note, rules, scenarios

HERE = Path(__file__).parent
SCENARIOS = scenarios.build()
app = FastAPI(title="Government region promotion check", version=__version__)


class Configs(BaseModel):
    staging: dict
    restricted: dict


def _compare(staging, restricted):
    try:
        return rules.compare(staging, restricted)
    except rules.ConfigError as exc:
        raise HTTPException(422, str(exc)) from exc


def _scenario(key):
    if key not in SCENARIOS:
        raise HTTPException(404, "unknown scenario")
    return SCENARIOS[key]


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__,
            "gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/scenarios")
def list_scenarios():
    return [{"id": k, "title": s["title"], "note": s["note"],
             "verdict": _compare(s["staging"], s["restricted"])["verdict"]}
            for k, s in SCENARIOS.items()]


@app.get("/api/scenarios/{key}")
def scenario(key: str):
    s = _scenario(key)
    return {"staging": s["staging"], "restricted": s["restricted"],
            "result": _compare(s["staging"], s["restricted"])}


@app.post("/api/scenarios/{key}/fix")
def fix(key: str):
    s = _scenario(key)
    fixed = rules.apply_fixes(s["staging"], s["restricted"])
    return {"restricted": fixed, "result": _compare(s["staging"], fixed)}


@app.post("/api/scenarios/{key}/note")
def change_note(key: str, request: Request):
    s = _scenario(key)
    visitor = (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
    return note.write(_compare(s["staging"], s["restricted"]), visitor=visitor)


@app.post("/api/compare")
def compare(body: Configs):
    return _compare(body.staging, body.restricted)
