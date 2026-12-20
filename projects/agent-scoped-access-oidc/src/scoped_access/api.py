import json
from pathlib import Path
from urllib.parse import parse_qsl

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

from .authz import AuthServer, OAuthError
from .resource import ResourceServer
from .world import API_AUDIENCE, CLIENTS, ISSUER, TOKEN_EXCHANGE, USERS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="agent-scoped-access-oidc")
auth = AuthServer()
rs = ResourceServer(auth)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/.well-known/openid-configuration")
def discovery():
    return {"issuer": ISSUER, "token_endpoint": "/oauth/token", "jwks_uri": "/.well-known/jwks.json",
            "revocation_endpoint": "/oauth/revoke", "id_token_signing_alg_values_supported": ["RS256"],
            "grant_types_supported": ["client_credentials", TOKEN_EXCHANGE],
            "scopes_supported": sorted({s for c in CLIENTS.values() for s in c["scopes"]})}


@app.get("/.well-known/jwks.json")
def jwks():
    return auth.jwks()


@app.post("/oidc/login")
async def login(request: Request):
    body = await request.json()
    try:
        return auth.login(body.get("user", ""))
    except OAuthError as exc:
        return JSONResponse({"error": exc.error, "error_description": exc.description}, exc.status)


@app.post("/oauth/token")
async def token(request: Request):
    raw = (await request.body()).decode()
    form = json.loads(raw) if "json" in request.headers.get("content-type", "") \
        else dict(parse_qsl(raw))
    try:
        return auth.token(form)
    except OAuthError as exc:
        rs.audit.append({"seq": len(rs.audit) + 1, "t": auth.now(), "call": f"TOKEN {form.get('grant_type', '?').split(':')[-1]}",
                         "agent": form.get("client_id"), "subject": None, "allowed": False,
                         "reason": f"{exc.error}: {exc.description}", "jti": None})
        return JSONResponse({"error": exc.error, "error_description": exc.description}, exc.status)


@app.post("/oauth/revoke")
async def revoke(request: Request):
    body = await request.json()
    auth.revoke(body.get("jti", ""))
    return {"revoked": sorted(auth.revoked)}


@app.post("/admin/rotate-key")
def rotate():
    return {"active": auth.rotate(), "jwks": [k["kid"] for k in auth.jwks()["keys"]]}


@app.post("/admin/advance")
async def advance(request: Request):
    body = await request.json()
    auth.offset += max(0, min(int(body.get("seconds", 0)), 86400))
    return {"offset": auth.offset}


@app.post("/admin/reset")
def reset():
    auth.reset()
    rs.reset()
    return {"ok": True}


@app.get("/api/state")
def state():
    s = rs.stats
    return {"clients": {k: {"owner": v["owner"], "scopes": v["scopes"], "ttl": v["ttl"],
                            "services": v["services"], "regions": v["regions"]} for k, v in CLIENTS.items()},
            "users": USERS, "audience": API_AUDIENCE, "offset": auth.offset,
            "keys": [{"kid": k.kid, "retired": k.retired} for k in auth.keys],
            "revoked": sorted(auth.revoked), "audit": rs.audit[-40:],
            "stats": {**s, "avg_verify_us": s["verify_us_total"] // max(s["verified"], 1)}}


@app.api_route("/api/{rest:path}", methods=["GET", "POST"])
async def resource(rest: str, request: Request):
    header = request.headers.get("authorization", "")
    bearer = header[7:] if header.lower().startswith("bearer ") else None
    d = rs.handle(request.method, f"api/{rest}", bearer)
    if d.allowed:
        return {"decision": "allow", "data": d.data}
    return JSONResponse({"decision": "deny", "reason": d.reason}, d.status)
