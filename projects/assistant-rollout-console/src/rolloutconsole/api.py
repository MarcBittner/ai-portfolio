"""FastAPI app: one GraphQL endpoint, a contract-check endpoint and a static console."""
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from rolloutconsole import __version__, contract, flags, graph

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="assistant-rollout-console", version=__version__, docs_url=None, redoc_url=None)

HEADERS = {
    "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Cache-Control": "no-store",
}


@app.middleware("http")
async def secure(request: Request, call_next):
    resp = await call_next(request)
    for k, v in HEADERS.items():
        resp.headers[k] = v
    return resp


class GqlIn(BaseModel):
    query: str = Field(max_length=4000)
    variables: dict | None = None


class DiffIn(BaseModel):
    old: str = Field(max_length=20000)
    new: str = Field(max_length=20000)


def _visitor(req: Request) -> str:
    return (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0].strip()


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.post("/graphql")
def gql(body: GqlIn, request: Request) -> dict:
    return graph.run(body.query, body.variables, _visitor(request))


@app.get("/api/schema")
def schema() -> dict:
    return {"sdl": graph.SDL.strip()}


@app.post("/api/contract")
def contract_check(body: DiffIn) -> dict:
    try:
        return contract.diff(body.old, body.new)
    except Exception as e:
        raise HTTPException(422, f"schema does not parse: {str(e)[:200]}") from e


@app.post("/api/reset")
def reset() -> dict:
    flags.store.reset()
    return {"ok": True}


@app.exception_handler(ValueError)
async def bad(_: Request, e: ValueError):
    return JSONResponse({"error": str(e)}, status_code=422)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
