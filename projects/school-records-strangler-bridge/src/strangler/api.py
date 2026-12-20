from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Header
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import legacy, modern, router

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="school-records-strangler-bridge")


class Login(BaseModel):
    user: str


class Mode(BaseModel):
    mode: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state() -> dict:
    s = router.STATE
    return {
        "modes": s.modes,
        "shadow_runs": s.shadow_runs,
        "shadow_mismatches": s.shadow_mismatches,
        "users": {k: v["role"] for k, v in legacy.USERS.items()},
        "students": sorted(legacy.STUDENTS),
        "roster": {k: v["TCHR"] for k, v in legacy.STUDENTS.items()},
    }


@app.post("/api/login")
def login(body: Login) -> JSONResponse:
    sid = legacy.login(body.user)
    if sid is None:
        return JSONResponse({"error": "unknown user"}, status_code=404)
    return JSONResponse({"session": sid, "user": body.user, "role": legacy.USERS[body.user]["role"]})


@app.get("/api/students/{student_id}/progress")
def progress(student_id: str, x_session: str = Header(default="")) -> JSONResponse:
    code, body = router.handle_progress(x_session, student_id)
    return JSONResponse(body, status_code=code)


@app.post("/api/routes/{route}/mode")
def set_mode(route: str, body: Mode) -> JSONResponse:
    if router.set_mode(route, body.mode) is None:
        return JSONResponse({"error": "unknown route or mode"}, status_code=400)
    return JSONResponse({"route": route, "mode": body.mode})


@app.get("/api/audit")
def audit() -> dict:
    return {"entries": router.STATE.audit[-30:], "total": len(router.STATE.audit)}


@app.get("/api/claims")
def claims(x_session: str = Header(default="")) -> JSONResponse:
    user = legacy.session_user(x_session)
    if user is None:
        return JSONResponse({"error": "no valid session"}, status_code=401)
    tok = modern.issue_token(user)
    return JSONResponse({"legacy_session": user, "token_claims": modern.claims(tok)})


@app.post("/api/reset")
def reset() -> dict:
    router.reset()
    return {"ok": True}
