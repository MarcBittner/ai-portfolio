from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import core, data

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Notice field retrainer", docs_url=None, redoc_url=None, openapi_url=None)


class Correction(BaseModel):
    doc: str = Field(max_length=40)
    field: str = Field(max_length=40)
    choice: int


class Run(BaseModel):
    corrections: list[Correction] = Field(default_factory=list, max_length=90)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def state():
    model, base = core.current()
    return {"admins": data.ADMINS, "labels": {f"{k}.{f}": f"{data.TITLES[k]}: {label}" for k, fs in data.FIELDS.items() for f, label, _ in fs},
            "docs": {d["id"]: {"title": data.TITLES[d["kind"]], "lines": d["text"].split("\n"),
                               "right": {f: d["truth"][f] for f, _, _ in data.FIELDS[d["kind"]]}} for d in core.INCOMING},
            "trained_on": len(core.TRAIN), "test_docs": len(core.GOLDEN), "current": base, "queue": core.queue(model)}


@app.post("/api/retrain")
def retrain(run: Run):
    try:
        return core.gate([(c.doc, c.field, c.choice) for c in run.corrections])
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
