from __future__ import annotations

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import data, exports, gate

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Sealed release gate", docs_url=None, redoc_url=None, openapi_url=None)


class Deviation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    finding: str = Field(max_length=40)
    reason: str = Field(max_length=300)
    approver: str = Field(max_length=60)
    until: str = Field(max_length=10)


class Choice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    release: Literal["2.5.0", "2.5.1", "2.5.2", "2.6.0"] = "2.5.0"
    changed: Literal["manifest.json", "manifest.sig", "values.yaml", "sbom.json"] | None = None
    deviations: list[Deviation] = Field(default_factory=list, max_length=8)
    at_window: bool = False
    steps: int = Field(default=0, ge=0, le=len(gate.STEPS))


class Refused(Exception):
    pass


def checked(choice: Choice) -> dict:
    out = choice.model_dump()
    for d in out["deviations"]:
        problem = gate.check_deviation(d)
        if problem:
            raise Refused(problem)
    return out


@app.exception_handler(Refused)
def refused(_: Request, exc: Refused):
    return JSONResponse({"error": str(exc)}, status_code=422)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    where = ".".join(str(p) for p in first["loc"] if p != "body") or "body"
    return JSONResponse({"error": f"{where}: {first['msg']}"}, status_code=422)


@app.middleware("http")
async def guard(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > 20_000:
        return JSONResponse({"error": "body: too large"}, status_code=413)
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/start")
def start():
    return {
        "vendor": data.VENDOR, "customer": data.CUSTOMER, "installed": data.INSTALLED, "gate_day": data.GATE_DAY,
        "releases": [{"id": k, "label": v["label"], "note": v["note"]} for k, v in data.RELEASES.items()],
        "rules": {
            "address": data.RULE_URL, "notice": data.NOTICE_URL, "kev": data.KEV_URL, "kev_version": data.KEV_VERSION, "pvr": data.RULE_PVR, "kev_rule": data.RULE_KEV,
            "table": [{"pain": p, "hours": list(h)} for p, h in data.TIMEFRAMES.items()],
        },
        "public_key": gate.PUBLIC_KEY.hex(),
    }


@app.post("/api/run")
def run(choice: Choice):
    return gate.run(checked(choice))


@app.post("/api/poam.csv")
def poam(choice: Choice):
    result = gate.run(checked(choice))
    if result["findings"] is None:
        raise Refused("release: the bundle was refused before its findings were read, so there is no list")
    return Response(exports.poam_csv(result), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": 'attachment; filename="poam.csv"'})


@app.post("/api/evidence.zip")
def evidence(choice: Choice):
    return Response(exports.evidence_zip(checked(choice)), media_type="application/zip", headers={"Content-Disposition": 'attachment; filename="evidence-pack.zip"'})


app.mount("/static", StaticFiles(directory=STATIC), name="static")
