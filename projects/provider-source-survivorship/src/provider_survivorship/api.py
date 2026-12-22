from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, engine, standards

app = FastAPI(title="provider-source-survivorship")
HERE = Path(__file__).parent


class RunRequest(BaseModel):
    as_of: int = data.LOADS[0]
    overrides: dict[str, str] = Field(default_factory=dict, max_length=10)
    gate: bool = True


class LineageRequest(RunRequest):
    npi: str
    field: str


class Ddl(BaseModel):
    ddl: str = Field(max_length=20_000)


def _run(req: RunRequest, **kwargs) -> dict:
    try:
        rules = engine.rules_with_top(kwargs.get("overrides", req.overrides))
        return engine.run(kwargs.get("as_of", req.as_of), rules, req.gate)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "index.html")


@app.get("/api/meta")
def meta() -> dict:
    return {
        "loads": [{"day": d, "date": data.day_text(d)} for d in data.LOADS],
        "fields": data.FIELDS,
        "sources": data.SOURCES,
        "providers": [{"npi": p[0], "name": p[1]} for p in data.PROVIDERS],
        "rules": {f: [{"source": s, "max_age_days": a} for s, a in r] for f, r in data.DEFAULT_RULES.items()},
        "sample_ddl": (HERE / "vendor_change.sql").read_text(),
    }


@app.post("/api/run")
def run(req: RunRequest) -> dict:
    result = _run(req)
    position = data.LOADS.index(req.as_of)
    since_load = engine.changes(_run(req, as_of=data.LOADS[position - 1]), result) if position else []
    by_rule = engine.changes(_run(req, overrides={}), result) if req.overrides else []
    return {
        "as_of_date": result["as_of_date"],
        "golden": result["golden"],
        "quality": result["quality"],
        "history_rows": len(result["history"]),
        "changed_since_last_load": since_load,
        "changed_by_rules": by_rule,
    }


@app.post("/api/lineage")
def lineage(req: LineageRequest) -> dict:
    try:
        return engine.lineage(_run(req), req.npi, req.field)
    except KeyError as e:
        raise HTTPException(404, "no value for that provider and field") from e


@app.post("/api/standards")
def check_ddl(body: Ddl) -> dict:
    return {"findings": standards.check(body.ddl), "rules": standards.RULES}
