from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import contract, cost, policy, rebaseline, retrieve

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_):
    retrieve.index()
    yield


app = FastAPI(title="Retrieval sign-off desk", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class CostIn(Strict):
    documents: int = Field(ge=0, le=10**8)
    tokens_per_document: int = Field(ge=1, le=10**6)
    chunk_tokens: int = Field(ge=20, le=8000)
    overlap_tokens: int = Field(ge=0, le=7999)
    changed_percent_per_month: float = Field(ge=0, le=100)
    queries_per_month: int = Field(ge=0, le=10**10)
    query_tokens: int = Field(ge=1, le=8000)
    min_ocu: float = Field(ge=0, le=1000)
    ocu_hour_usd: float = Field(ge=0, le=100)
    embed_usd_per_million_tokens: float = Field(ge=0, le=1000)
    api_lambda_usd_per_million_requests: float = Field(ge=0, le=1000)
    reembeds_per_year: float = Field(ge=0, le=52)


class Row(Strict):
    source: str = Field(min_length=1, max_length=80)
    documents: int = Field(ge=0, le=10**9)
    gigabytes: float = Field(ge=0, le=10**7)
    without_access_groups: int = Field(default=0, ge=0, le=10**9)


class Inventory(Strict):
    rows: list[Row] = Field(max_length=20)


class Policy(Strict):
    text: str = Field(max_length=20000)


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/setup")
def setup():
    return {
        "key": contract.DEMO_KEY,
        "users": {k: v for k, v in retrieve.USERS.items()},
        "cost": cost.DEFAULTS,
        "design": rebaseline.DESIGN,
        "inventory": rebaseline.EXAMPLE,
        "sample_policy": policy.SAMPLE,
        "components": {k: policy.least_privilege(k) for k in policy.COMPONENTS},
    }


@app.post("/{version}/retrieve")
async def retrieval(version: str, request: Request):
    raw = bytearray()
    async for part in request.stream():
        raw += part
        if len(raw) > 4000:
            break
    client = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "unknown")
    status, body = contract.handle(request.headers, raw.decode("utf-8", "replace"), client=client, path_version=version)
    return JSONResponse(body, status_code=status, headers={"Cache-Control": "no-store"})


@app.post("/api/cost")
def costs(body: CostIn):
    try:
        return cost.estimate(body.model_dump())
    except ValueError as e:
        raise HTTPException(422, str(e)) from None


@app.post("/api/rebaseline")
def baseline(body: Inventory):
    return {"rows": rebaseline.check([r.model_dump() for r in body.rows])}


@app.post("/api/policy")
def policy_review(body: Policy):
    try:
        return policy.review(body.text)
    except ValueError as e:
        return JSONResponse({"detail": str(e)}, status_code=422)


