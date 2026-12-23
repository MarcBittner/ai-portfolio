"""Stateless API: the browser holds the added measurements and priorities."""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import check, excursion, query, reason, rules

app = FastAPI(title="Lot disposition reasoner")


class Scenario(BaseModel):
    cd: dict[str, int] = Field(default_factory=dict, max_length=20)
    added: list[tuple[str, str]] = Field(default_factory=list, max_length=2)


class Question(Scenario):
    measure: str
    group: str
    lot_class: str = "lot"
    verdict: str = "any"


def solved(s: Scenario):
    if any(not 200 <= v <= 400 for v in s.cd.values()):
        raise ValueError("CD must be between 20.0 and 40.0 nm")
    order = rules.priorities(s.added)
    return reason.evaluate(s.cd, order), order


@app.exception_handler(ValueError)
def bad_request(_, err: ValueError):
    raise HTTPException(400, str(err))


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/evaluate")
def evaluate(s: Scenario):
    lots, order = solved(s)
    return {
        "lots": lots,
        "rules": rules.describe(),
        "priorities": order,
        "chambers": excursion.chambers(),
        "commonality": excursion.commonality(lots),
        "program": rules.program(order),
    }


@app.post("/api/check")
def check_rules(s: Scenario):
    return check.check(rules.priorities(s.added))


@app.post("/api/query")
def ask(q: Question):
    lots, _ = solved(q)
    sql, params = query.compile_sql(q.measure, q.group, q.lot_class, q.verdict, lots)
    return {"sql": sql, "params": params, **query.run(sql, params, lots)}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")
