from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .fleet import check_fleet
from .iac import BadRepo, plan_change
from .org import check_org
from .samples import CHANGES, FLEET, ORG, REPO

app = FastAPI(title="EKS fleet and IaC desk")


class Body(BaseModel):
    data: dict
    changed: list[str] = []


def _guard(d: dict) -> None:
    if len(str(d)) > 200_000:
        raise HTTPException(413, "input too large for this demo")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/samples")
def samples() -> dict:
    return {"fleet": FLEET, "org": ORG, "repo": REPO, "changes": CHANGES}


@app.post("/api/fleet")
def fleet(b: Body) -> dict:
    _guard(b.data)
    try:
        return {"findings": check_fleet(b.data)}
    except (KeyError, ValueError, TypeError, AttributeError) as exc:
        raise HTTPException(422, f"bad fleet input: {exc}") from exc


@app.post("/api/org")
def org(b: Body) -> dict:
    _guard(b.data)
    try:
        return {"findings": check_org(b.data)}
    except (KeyError, ValueError, TypeError, AttributeError) as exc:
        raise HTTPException(422, f"bad org input: {exc}") from exc


@app.post("/api/iac")
def iac(b: Body) -> dict:
    _guard(b.data)
    try:
        return plan_change(b.data, b.changed)
    except (BadRepo, KeyError, TypeError, AttributeError) as exc:
        raise HTTPException(422, f"bad repo input: {exc}") from exc
