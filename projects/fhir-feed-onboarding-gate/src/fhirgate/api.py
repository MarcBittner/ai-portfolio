from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evalrun, mapping, pipeline
from .ask import ask
from .feeds import EVAL_FEEDS, HARBOR_CSV, INJECTION, TENANTS
from .fields import FIELDS
from .isolation import seeded, suite
from .store import FLAWS

app = FastAPI(title="fhir-feed-onboarding-gate")
STATIC = Path(__file__).parent / "static"
STORE = seeded()


class Csv(BaseModel):
    csv: str = Field(max_length=6000)


class Load(Csv):
    mapping: dict[str, str]
    approved_by: str = Field(max_length=60)


class Ask(BaseModel):
    tenant: str
    question: str = Field(max_length=300)


class Flaws(BaseModel):
    flaws: list[str] = []


def visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[-1].strip() or (request.client.host if request.client else "")


def rows_of(text: str) -> tuple[list[str], list[dict]]:
    cols, rows = mapping.parse_csv(text)
    if not rows or len(cols) > 30 or len(rows) > 50:
        raise HTTPException(422, "need a header row, 1-50 data rows and at most 30 columns")
    return cols, rows


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/sample")
def sample() -> dict:
    dictionary = dict(zip(mapping.parse_csv(HARBOR_CSV)[0], EVAL_FEEDS[0][2], strict=True))
    return {"csv": HARBOR_CSV, "tenants": TENANTS, "flaws": FLAWS, "injection": INJECTION,
            "fields": list(FIELDS), "dictionary": dictionary}


@app.post("/api/map")
def map_columns(body: Csv, request: Request) -> dict:
    rows_of(body.csv)
    return mapping.propose(body.csv, visitor(request))


@app.post("/api/load")
def load(body: Load) -> dict:
    cols, rows = rows_of(body.csv)
    chosen = {c: f for c, f in body.mapping.items() if c in cols and f}
    if not body.approved_by.strip():
        raise HTTPException(403, "a person must approve the mapping before anything loads")
    if len(set(chosen.values())) != len(chosen):
        raise HTTPException(422, "two columns map to the same field")
    if gap := pipeline.missing(chosen):
        raise HTTPException(422, f"required fields not mapped: {', '.join(gap)}")
    result = pipeline.run(rows, chosen)
    STORE.scope("harbor").put(result["resources"])
    return result


@app.post("/api/ask")
def ask_route(body: Ask, request: Request) -> dict:
    # The tenant selector stands in for the caller's access token.
    if body.tenant not in TENANTS:
        raise HTTPException(403, "unknown tenant")
    return ask(STORE.scope(body.tenant), body.question, visitor(request))


@app.post("/api/attack")
def attack(body: Flaws) -> dict:
    return suite(frozenset(body.flaws) & FLAWS.keys())


@app.post("/api/gate")
def gate(body: Flaws, request: Request, model: bool = False) -> dict:
    return evalrun.evaluate(visitor(request), model, frozenset(body.flaws) & FLAWS.keys())
