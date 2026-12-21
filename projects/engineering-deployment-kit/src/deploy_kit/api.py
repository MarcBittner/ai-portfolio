from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import pipeline, standards

app = FastAPI(title="engineering-deployment-kit")
_UI = Path(__file__).with_name("ui.html")


class RunIn(BaseModel):
    customer: str
    extra_layers: dict[str, str] = Field(default_factory=dict)
    accept_model: bool = False


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return _UI.read_text()


@app.get("/api/customers")
def customers() -> list[dict]:
    return [{"id": k, "name": v["name"], "standards": v["standards"], "source_layers": v["bim"]["layers"]} for k, v in standards.CUSTOMERS.items()]


@app.post("/api/run")
def run(body: RunIn) -> dict:
    if body.customer not in standards.CUSTOMERS:
        raise HTTPException(404, "unknown customer")
    return pipeline.run(body.customer, body.extra_layers, body.accept_model)
