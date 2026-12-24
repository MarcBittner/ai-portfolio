from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .counts import spread_of_counts
from .model import DISTRIBUTIONS, Design, ReaderError
from .sample import CURRENT, QUERIES, SCALE, TABLES
from .script import rebuild
from .search import Week, ladder
from .warehouse import Warehouse, candidates, row_count, size_gb

SHARES = (0, 5, 10, 22, 35)
app = FastAPI(title="Synapse Hash Key Bench")
warehouse = Warehouse()


class QueryIn(BaseModel):
    name: str = Field(max_length=80)
    runs: int = Field(ge=0, le=100_000)
    sql: str = Field(max_length=20_000)  # the reader of one query refuses more than 4,000 without stopping the others


class BenchIn(BaseModel):
    designs: dict[str, str]
    loads: dict[str, int] = {}
    queries: list[QueryIn] = Field(min_length=1, max_length=12)
    guests: int = 22
    move_factor: float = Field(default=4, ge=0.5, le=20)


class CountsIn(BaseModel):
    text: str = Field(max_length=600_000)
    total: int | None = Field(default=None, ge=1, le=10**15)


@app.exception_handler(ReaderError)
async def reader_error(_: Request, e: ReaderError) -> JSONResponse:
    return JSONResponse({"message": str(e)}, 422)


@app.exception_handler(RequestValidationError)
async def shape_error(_: Request, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    if first["loc"][-1] == "text" and first["type"] == "string_too_long":
        return JSONResponse({"message": "The pasted list is longer than 600,000 characters. Paste fewer keys."}, 422)
    if first["loc"][-1] == "total":
        return JSONResponse({"message": "Rows in the whole table: write a whole number above 0."}, 422)
    where = " ".join(str(x) for x in first["loc"][1:])
    return JSONResponse({"message": f"{where or 'Request'}: {first['msg']}."}, 422)


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/sample")
def sample() -> dict:
    return {
        "designs": CURRENT,
        "loads": {t.name: t.loads for t in TABLES.values()},
        "queries": [{"name": n, "runs": r, "sql": s} for n, r, s in QUERIES],
        "guests": 22, "move_factor": 4, "shares": SHARES, "scale": SCALE,
        "tables": [{"name": t.name, "columns": [{"name": c.name, "type": c.type} for c in t.columns], "rows": row_count(t.name),
                    "gb": size_gb(t.name), "options": [d.label() for d in candidates()[t.name]]} for t in TABLES.values()],
    }


def _designs(given: dict[str, str]) -> dict[str, Design]:
    out = {}
    for name, options in candidates().items():
        design = Design.parse(given.get(name, CURRENT[name]))
        if design not in options:
            raise ReaderError(f"{name} cannot be {design.label()} here. Possible: {', '.join(o.label() for o in options)}.")
        out[name] = design
    return out


@app.post("/api/bench")
def bench(body: BenchIn) -> dict:
    if body.guests not in SHARES:
        raise ReaderError(f"guests has to be one of {', '.join(map(str, SHARES))}.")
    share = body.guests / 100
    today = _designs(body.designs)
    loads = {n: min(max(body.loads.get(n, t.loads), 0), 1000) for n, t in TABLES.items()}
    stats, runs, problems = [], [], {}
    for i, q in enumerate(body.queries):
        try:
            stats.append(warehouse.stats(share, q.name or f"Query {i + 1}", q.runs, q.sql))
            runs.append(q.runs)
        except ReaderError as e:
            problems[i] = str(e)
    if not stats:
        raise ReaderError(next(iter(problems.values())))
    week = Week(stats, runs, loads, body.move_factor)
    rungs = ladder(week, today)
    order = [i for i in range(len(body.queries)) if i not in problems]

    def costs(designs: dict[str, Design]) -> list[dict]:
        out = []
        for k, i in enumerate(order):
            p = week.plan(k, designs)
            out.append({"index": i, "read": p.read, "moved": p.moved, "cost": p.cost, "week": p.cost * runs[k],
                        "steps": [{"kind": s.kind, "text": s.text, "gb": float(s.gb)} for s in p.steps]})
        return out

    used = {n: set() for n in TABLES}
    for s in stats:
        for e in s.query.edges:
            used[s.query.tables[e.left]].add(e.left_column)
            used[s.query.tables[e.right]].add(e.right_column)
        for i, c in s.query.groups:
            used[s.query.tables[i]].add(c)

    def spread(name: str, design: Design) -> dict:
        if design.kind != "HASH":
            even = row_count(name) / DISTRIBUTIONS if design.kind == "ROUND_ROBIN" else row_count(name)
            return {"rows": [even] * DISTRIBUTIONS, "hot": None, "skew": 1.0}
        s = warehouse.spread(share, name, design.column)
        return {**s, "skew": max(s["rows"]) / (sum(s["rows"]) / DISTRIBUTIONS)}

    return {
        "tables": {n: spread(n, d) for n, d in today.items()},
        "options": {n: {d.label(): spread(n, d)["skew"] for d in options} for n, options in candidates().items()},
        "problems": problems,
        "rungs": [{
            "cost": r["cost"], "copying": week.copying(r["designs"]), "changed": r["changed"],
            "designs": {n: d.label() for n, d in r["designs"].items()},
            "queries": costs(r["designs"]),
            "tables": {n: spread(n, r["designs"][n]) for n in r["changed"]},
            "script": "\n\n".join(rebuild(n, r["designs"][n], used[n], warehouse.not_numbers(share, n, TABLES[n].numeric_text[0])
                                          if r["designs"][n].fixed else 0) for n in r["changed"]),
        } for r in rungs],
    }


@app.post("/api/counts")
def counts(body: CountsIn) -> dict:
    return spread_of_counts(body.text, body.total)


web = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if web.is_dir():
    app.mount("/", StaticFiles(directory=web, html=True), name="web")
