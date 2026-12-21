from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel

from . import engine, model

app = FastAPI(title="custody-dfd-threat-modeler")
STATIC = Path(__file__).parent / "static"


class Design(BaseModel):
    design: dict


class Compare(BaseModel):
    before: dict
    after: dict


class Change(BaseModel):
    design: dict
    change: dict


def _run(fn, *a):
    try:
        return fn(*a)
    except (ValueError, KeyError) as e:
        raise HTTPException(422, str(e)) from e


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index():
    return (STATIC / "index.html").read_text(encoding="utf-8")


@app.get("/api/samples")
def samples():
    return [{"key": k, "name": model.sample(k)["name"], "summary": model.sample(k)["summary"]} for k in model.SAMPLES]


@app.get("/api/samples/{key}")
def get_sample(key: str):
    if key not in model.SAMPLES:
        raise HTTPException(404, "unknown sample")
    return model.sample(key)


@app.get("/api/schema")
def schema():
    return {"zones": model.ZONES, "component_fields": model.COMPONENT_FIELDS, "flow_fields": model.FLOW_FIELDS}


@app.post("/api/analyze")
def analyze(body: Design):
    return _run(engine.analyze, body.design)


@app.post("/api/apply")
def apply(body: Change):
    after = _run(engine.apply_change, body.design, body.change)
    return {"design": after, "result": _run(engine.analyze, after), "delta": _run(engine.compare, body.design, after)}


@app.post("/api/compare")
def compare(body: Compare):
    return _run(engine.compare, body.before, body.after)


@app.post("/api/register.csv", response_class=PlainTextResponse)
def register_csv(body: Design):
    return engine.register_csv(_run(engine.analyze, body.design))


@app.post("/api/review.md", response_class=PlainTextResponse)
def review_doc(body: Design):
    return engine.design_doc(body.design, _run(engine.analyze, body.design))
