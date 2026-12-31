from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse

from . import concepts as c
from .data import generate

app = FastAPI(title="Audit concept bench")
CLAIMS = generate()
BY_ID = {x.id: x for x in CLAIMS.lines}
PAGE = Path(__file__).parent / "static" / "index.html"


@app.middleware("http")
async def no_store(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    return response


def concept_of(key: str) -> c.Concept:
    if key not in c.CONCEPTS:
        raise HTTPException(404, f"concept: unknown value {key!r}")
    return c.CONCEPTS[key]


def settings_of(concept: c.Concept, request: Request) -> tuple[dict[str, int], int]:
    cfg = c.defaults(concept)
    bar = 90
    bounds = {s.name: (s.low, s.high) for s in concept.settings} | {"terms": (0, 1), "bar": (50, 100)}
    for name, raw in request.query_params.items():
        if name == "line":
            continue
        if name not in bounds:
            raise HTTPException(422, f"{name}: this concept has no such setting")
        low, high = bounds[name]
        if not (raw.isdecimal() and len(raw) <= 3 and low <= int(raw) <= high):
            raise HTTPException(422, f"{name}: a whole number from {low} to {high}")
        if name == "bar":
            bar = int(raw)
        else:
            cfg[name] = int(raw)
    return cfg, bar


@app.get("/")
def page() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/health")
def health() -> dict:
    return {"ok": True, "lines": len(CLAIMS.lines)}


@app.get("/api/concepts")
def concepts() -> list[dict]:
    return [
        {
            "key": k.key, "title": k.title, "vertical": k.vertical, "logic": k.logic,
            "settings": [vars(s) for s in k.settings], "term": k.term.text if k.term else None,
        }
        for k in c.CONCEPTS.values()
    ]


@app.get("/api/backtest/{key}")
def backtest(key: str, request: Request) -> dict:
    concept = concept_of(key)
    cfg, bar = settings_of(concept, request)
    return c.backtest(CLAIMS, concept, cfg, bar)


@app.get("/api/evidence/{key}")
def evidence(key: str, line: str) -> dict:
    concept = concept_of(key)
    if line not in BY_ID:
        raise HTTPException(404, f"line: unknown value {line!r}")
    return c.evidence(CLAIMS, concept, BY_ID[line])


@app.get("/api/spec/{key}", response_class=PlainTextResponse)
def spec(key: str, request: Request) -> str:
    concept = concept_of(key)
    cfg, bar = settings_of(concept, request)
    return c.spec(CLAIMS, concept, cfg, bar)


@app.get("/api/leads")
def leads() -> dict:
    return {"pairs": c.pairs(CLAIMS), "outliers": c.outliers(CLAIMS)}
