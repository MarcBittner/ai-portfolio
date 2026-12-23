from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from . import rules, usage
from .render import LEVELS, MAX_OVERRIDE, BadValues, check_override, render
from .state import Refused, Releases

app = FastAPI(title="Impact level chart gate")
releases = Releases()
STATIC = Path(__file__).parent / "static"

CHANGES = [
    {"id": "upgrade", "name": "Map server 11.4.0 upgrade", "values": """workloads:
  mapServer:
    image: {tag: "11.4.0", digest: "sha256:2b7d4f6a8c0e1d3f5a7b9c1e3d5f7a9b0c2e4d6f8a1b3c5e7d9f0a2b4c6e8d0f"}
"""},
    {"id": "debug", "name": "Debug shortcut: privileged map server", "values": """workloads:
  mapServer:
    securityContext:
      privileged: true
      runAsNonRoot: false
"""},
    {"id": "password", "name": "Database password typed into values", "values": """workloads:
  dataStore:
    env:
      DB_PASSWORD: "example-only-not-a-real-password"
"""},
    {"id": "rbac", "name": "Pipeline role widened to everything", "values": """pipeline:
  rules:
    - apiGroups: ["*"]
      resources: ["*"]
      verbs: ["*"]
"""},
    {"id": "tagonly", "name": "Hotfix image with a tag and no digest", "values": """workloads:
  portal:
    image: {tag: "11.3.1-hotfix", digest: ""}
"""},
    {"id": "tags", "name": "Cost center tag left empty", "values": """tags:
  costCenter: ""
"""},
]


class Change(BaseModel):
    values: str = Field("", max_length=MAX_OVERRIDE)


class Deploy(Change):
    level: str
    name: str = Field("Custom change", max_length=80)


def _level(level: str) -> str:
    if level not in LEVELS:
        raise HTTPException(404, "Impact level must be il2, il4 or il5.")
    return level


@app.exception_handler(BadValues)
def bad_values(_req, exc):
    return PlainTextResponse(str(exc), status_code=422)


@app.exception_handler(Refused)
def refused(_req, exc):
    return PlainTextResponse(str(exc), status_code=409)


@app.get("/health")
def health():
    render("il2")
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state():
    return {"changes": CHANGES, "levels": {lv: releases.current(lv) for lv in LEVELS}, "log": releases.log}


@app.post("/api/check")
def check(change: Change):
    override = check_override(change.values)
    out = {}
    for lv in LEVELS:
        manifest, docs = render(lv, override, releases.current(lv)["sizing"])
        findings = rules.evaluate(lv, docs)
        out[lv] = {"findings": findings, "blocked": any(f["blocking"] for f in findings), "manifest": manifest}
    return out


@app.post("/api/deploy")
def deploy(req: Deploy):
    return releases.deploy(_level(req.level), req.name, check_override(req.values))


@app.post("/api/rollback/{level}")
def rollback(level: str):
    return releases.rollback(_level(level))


def _profile(level: str) -> dict:
    try:
        now = releases.current(level)
        return usage.profile(level, render(level, now["values"], now["sizing"])[1])
    except (ValueError, KeyError, TypeError) as e:
        raise HTTPException(422, f"Cannot size this release: {e}") from e


@app.get("/api/usage/{level}")
def get_usage(level: str):
    prof = _profile(_level(level))
    return {**prof, "rightsizing_values": usage.rightsizing_values(prof)}


@app.post("/api/resize/{level}")
def resize(level: str):
    return releases.resize(_level(level), usage.rightsizing_values(_profile(level)))


@app.get("/api/usage/{level}/spec.csv")
def spec_sheet(level: str):
    return PlainTextResponse(usage.csv_sheet(_profile(_level(level))), media_type="text/csv",
                             headers={"Content-Disposition": f"attachment; filename=workload-spec-{level}.csv"})


@app.post("/api/reset")
def reset():
    releases.reset()
    return {"status": "reset"}
