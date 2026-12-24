from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .data import DIMENSIONS
from .evaluate import Suite
from .models import PRODUCTION, SPECS

STATIC = Path(__file__).parent / "static"


@lru_cache(maxsize=1)
def suite() -> Suite:
    s = Suite()
    for model_id in SPECS:
        s.report(model_id)
    return s


@asynccontextmanager
async def lifespan(_app):
    suite()
    yield


app = FastAPI(title="Therapy transcript release gate", lifespan=lifespan)


class Transcript(BaseModel):
    text: str = Field(min_length=3, max_length=4000)
    model: str = "v3"


def known(model_id: str) -> str:
    if model_id not in SPECS:
        raise HTTPException(404, "unknown model")
    return model_id


def parse(text: str) -> list[tuple[str, str]]:
    turns = []
    for line in text.splitlines():
        who, sep, said = line.partition(":")
        if sep and said.strip():
            turns.append((who.strip().title(), said.strip()))
        elif line.strip():
            raise HTTPException(422, "Write each line as 'Speaker: what they said'.")
    if not turns:
        raise HTTPException(422, "Write at least one line as 'Speaker: what they said'.")
    return turns


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/models")
def models():
    return [
        {"id": s.id, "name": s.name, "note": s.note, "production": s.id == PRODUCTION}
        for s in SPECS.values()
    ]


@app.get("/api/report/{model_id}")
def report(model_id: str):
    return suite().report(known(model_id))


@app.get("/api/agreement")
def agreement():
    return suite().agreement()


@app.get("/api/case/{case_id}")
def case(case_id: str, model: str = "v3"):
    found = suite().case(case_id, known(model))
    if not found:
        raise HTTPException(404, "unknown case")
    return found


@app.post("/api/score")
def score(body: Transcript):
    turns = parse(body.text)
    s = suite()
    new = s.models[known(body.model)].probabilities([turns])
    base = s.models[PRODUCTION].probabilities([turns])
    return [{"dimension": d, "production": base[d][0], "candidate": new[d][0]} for d in DIMENSIONS]
