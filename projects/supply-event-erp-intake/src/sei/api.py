from __future__ import annotations

import os
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import auth
from .contract import CONTRACT_VERSION, json_schema
from .pipeline import Pipeline

app = FastAPI(title="Supply event to ERP intake", version="0.1.0")
pipe = Pipeline()
WEB = Path(os.environ.get("SEI_WEB", Path(__file__).resolve().parents[2] / "web"))


def need(scope: str):
    def dep(authorization: str | None = Header(default=None)) -> dict:
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(401, "missing bearer token", headers={"WWW-Authenticate": "Bearer"})
        claims = auth.verify(authorization[7:])
        if not claims:
            raise HTTPException(401, "token invalid or expired", headers={"WWW-Authenticate": "Bearer"})
        if scope not in claims["scope"].split():
            raise HTTPException(403, f"{claims['sub']} lacks scope {scope}")
        return claims

    return dep


class TokenRequest(BaseModel):
    client_id: str
    client_secret: str


class ErpSwitch(BaseModel):
    outage: bool | None = None
    lose_next_reply: bool | None = None


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "contract": CONTRACT_VERSION}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(WEB / "index.html")


@app.get("/contract")
def contract() -> dict:
    return json_schema()


@app.get("/auth/clients")
def clients() -> list[dict]:
    return [{"client_id": k, "client_secret": v["secret"], "scopes": v["scopes"]} for k, v in auth.CLIENTS.items()]


@app.post("/auth/token")
def token(req: TokenRequest) -> dict:
    t = auth.issue(req.client_id, req.client_secret)
    if not t:
        raise HTTPException(401, "unknown client or wrong secret")
    return {"access_token": t, "token_type": "Bearer", "expires_in": auth.TTL_S, "scope": " ".join(auth.CLIENTS[req.client_id]["scopes"])}


@app.post("/v1/events")
def post_event(raw: dict, _: dict = Depends(need("events:write"))) -> JSONResponse:
    code, body = pipe.ingest(raw)
    return JSONResponse(body, status_code=code)


@app.patch("/v1/events/{event_id}")
def fix_event(event_id: str, fields: dict, _: dict = Depends(need("events:write"))) -> JSONResponse:
    code, body = pipe.complete(event_id, fields)
    return JSONResponse(body, status_code=code)


@app.get("/v1/events")
def list_events(_: dict = Depends(need("events:read"))) -> list[dict]:
    return pipe.events_view()


@app.get("/v1/events/{event_id}/trace")
def trace(event_id: str, _: dict = Depends(need("events:read"))) -> dict:
    t = pipe.trace(event_id)
    if not t:
        raise HTTPException(404, "unknown event")
    return t


@app.get("/v1/dashboard")
def dashboard(_: dict = Depends(need("events:read"))) -> dict:
    return pipe.dashboard()


@app.post("/v1/ops/retry")
def retry(_: dict = Depends(need("ops:admin"))) -> dict:
    return pipe.retry_pass()


@app.post("/v1/ops/replay/{event_id}")
def replay(event_id: str, _: dict = Depends(need("ops:admin"))) -> JSONResponse:
    code, body = pipe.replay(event_id)
    return JSONResponse(body, status_code=code)


@app.post("/v1/ops/erp")
def erp_switch(sw: ErpSwitch, _: dict = Depends(need("ops:admin"))) -> dict:
    return pipe.set_erp(sw.outage, sw.lose_next_reply)


@app.post("/v1/ops/reset")
def reset(_: dict = Depends(need("ops:admin"))) -> dict:
    pipe.reset()
    return {"reset": True}
