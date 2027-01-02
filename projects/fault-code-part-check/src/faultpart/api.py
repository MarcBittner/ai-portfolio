"""The page and its three routes. Nothing a visitor sends is kept."""

import json
import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from faultpart import graph, readers
from faultpart.world import COMPONENTS, MACHINE_TYPES

STATIC = Path(__file__).parent / "static"
PREPARED = (1, 2, 3, 4, 6, 7, 8, 15)

app = FastAPI(title="Fault code to part", docs_url=None, redoc_url=None, openapi_url=None)


class Find(BaseModel):
    n: int = Field(ge=1, le=60)
    reader: Literal["small", "large", "cascade"]


def label(fault):
    kind = MACHINE_TYPES[fault["serial"].split("-")[0]]
    codes = " and ".join(
        f"{c['spn']}/{c['fmi']} ({COMPONENTS[c['spn']].name if c['spn'] in COMPONENTS else 'unknown'}"
        f"{'' if c['active'] else ', stored'})" for c in fault["codes"])
    return f"{kind.capitalize()} {fault['serial']}, code {codes}"


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/start")
def start():
    evaluation = json.loads((readers.DATA / "evaluation.json").read_text())
    prices = json.loads((readers.DATA / "prices.json").read_text())
    recorded = {size: {"model": entry["model"], "date": entry["date"]}
                for size, entry in readers.recordings().items()}
    return {
        "faults": [{"n": n, "label": label(f), "prepared": n in PREPARED} for n, f in graph.FAULTS.items()],
        "evaluation": evaluation, "prices": prices, "recorded": recorded,
    }


@app.post("/api/find")
async def find(body: Find):
    try:
        result = await graph.arun(body.n, body.reader)
    except readers.NoRecording as missing:
        raise HTTPException(409, str(missing)) from missing
    return {k: v for k, v in result.items() if k != "prompt"}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")


def main():
    import uvicorn

    os.environ.setdefault("LANGSMITH_TRACING", "false")
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
