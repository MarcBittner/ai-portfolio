from pathlib import Path

from fastapi import FastAPI, Header, Request
from fastapi.responses import FileResponse, JSONResponse

from tokenledger import mcp
from tokenledger.service import TOKENS, Service

app = FastAPI(title="agent-token-spend-chargeback-mcp")
svc = Service()
STATIC = Path(__file__).parent / "static"


def _bearer(authorization: str | None) -> str | None:
    return authorization[7:] if authorization and authorization.lower().startswith("bearer ") else None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/mcp")
async def mcp_endpoint(request: Request, authorization: str | None = Header(default=None)):
    try:
        msg = await request.json()
    except ValueError:
        return JSONResponse(mcp._err(None, -32700, "parse error"))
    out = mcp.handle(svc, _bearer(authorization), msg)
    return JSONResponse(out) if out is not None else JSONResponse(None, status_code=202)


@app.get("/api/tokens")
def tokens():
    return [{"token": t, "name": v["name"], "role": v["role"], "scopes": sorted(v["scopes"])} for t, v in TOKENS.items()]


@app.get("/api/audit")
def audit():
    return {"entries": svc.audit.entries, "verify": svc.audit.verify()}


@app.post("/api/audit/tamper")
def tamper():
    for e in svc.audit.entries:
        if e["action"] == "request_budget_increase" and e["outcome"] == "ok":
            e["detail"] = {**e["detail"], "amount": 1}
            return {"tampered_seq": e["seq"], "verify": svc.audit.verify()}
    return JSONResponse({"error": "make a request first"}, status_code=409)


@app.post("/api/reset")
def reset():
    global svc
    svc = Service()
    return {"ok": True}
