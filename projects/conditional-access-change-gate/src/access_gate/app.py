from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import data
from . import policy as pol
from .store import Refused, Store

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Conditional Access change gate")
app.mount("/static", StaticFiles(directory=STATIC), name="static")
store = Store()


class Change(BaseModel):
    change: Literal["compliant-device", "block-legacy", "admin-keys"]
    ring: Literal["pilot", "all"] = "all"
    exclude: list[Literal["emergency-access", "service-accounts"]] = []


class Rollout(Change):
    mode: Literal["report", "enforce", "rollback"]
    author: str = Field("eng01", max_length=40)
    approver: str = Field("eng02", max_length=40)


class Elevation(BaseModel):
    user: str = Field(max_length=40)
    role: Literal["Intune Administrator", "User Administrator", "Conditional Access Administrator",
                  "Global Administrator"]
    hours: int = Field(ge=1, le=24)
    reason: str = Field(max_length=200)
    approver: str = Field(max_length=40)


@app.exception_handler(Refused)
def refused(_, exc: Refused):
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/options")
def options():
    return {"changes": {k: v["title"] for k, v in pol.CHANGES.items()}, "rings": pol.RINGS,
            "exclusions": pol.EXCLUSIONS, "eligible": data.ELIGIBLE, "roles": data.ROLES,
            "accounts": len(data.accounts())}


@app.post("/api/what-if")
def what_if(body: Change):
    return pol.what_if(pol.policy(body.change, body.ring, body.exclude))


@app.post("/api/rollout")
def rollout(body: Rollout):
    return store.rollout(body.change, body.ring, body.exclude, body.mode, body.author, body.approver)


@app.get("/api/access")
def access():
    active = store.active_grants()
    standing = [{"user": u, "role": r, "expected": u.startswith("breakglass")} for u, r in data.STANDING.items()]
    return {"active": active, "standing": standing}


@app.post("/api/access/elevate")
def elevate(body: Elevation):
    if len(store.grants) >= 200:
        raise HTTPException(429, "Press Reset demo data.")
    return store.elevate(body.user, body.role, body.hours, body.reason, body.approver)


@app.post("/api/access/advance")
def advance():
    if store.offset_hours < 96:
        store.advance(4)
    return access()


@app.get("/api/lifecycle")
def lifecycle():
    return store.hr_view()


@app.post("/api/lifecycle/run")
def lifecycle_run():
    return store.run_hr()


@app.get("/api/evidence")
def evidence():
    return {"verify": store.verify(), "entries": store.log[-500:]}


@app.post("/api/reset")
def reset():
    store.reset()
    return {"status": "reset"}
