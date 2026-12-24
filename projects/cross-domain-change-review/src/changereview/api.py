import gzip
import json
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse

from . import gate
from .changes import CHANGES, settings_for
from .settings import DEFAULTS, key, tfvars

HERE = Path(__file__).parent
MAX_BODY = 200_000

app = FastAPI(title="Cross-domain change review", docs_url=None, redoc_url=None)


@lru_cache(maxsize=1)
def plans() -> dict:
    return json.loads(gzip.decompress((HERE / "plans.json.gz").read_bytes()))


@app.get("/health")
def health() -> dict:
    return {"ok": True, "plans": len(plans())}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/changes")
def changes() -> dict:
    return {"changes": [{**c, "settings": settings_for(c)} for c in CHANGES], "defaults": DEFAULTS}


@app.get("/api/run")
def run(reporting_sync: bool = False, guard_copies: int = Query(2, ge=1, le=2), db_standby: bool = True, backup_days: int = 14, image_pinned: bool = True, broad_access: bool = False) -> dict:
    settings = {"reporting_sync": reporting_sync, "guard_copies": guard_copies, "db_standby": db_standby, "backup_days": backup_days, "image_pinned": image_pinned, "broad_access": broad_access}
    plan = plans().get(key(settings))
    if plan is None:
        raise HTTPException(422, "backup_days must be 1, 14 or 30")
    return {**gate.review(plan), "drill": gate.zone_loss(plan), "tfvars": tfvars(settings), "terraform_version": plan["terraform_version"]}


@app.post("/api/check")
async def check(request: Request) -> dict:
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BODY:
            raise HTTPException(413, "plan too large for this demo (200 KB at most)")
    try:
        plan = json.loads(bytes(body))
        return {**gate.review(plan), "drill": gate.zone_loss(plan)}
    except gate.BadPlan as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ValueError, RecursionError) as exc:
        raise HTTPException(422, "that is not valid JSON") from exc
