from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .checks import CHECKS, self_test, validate_change
from .controls import CONTROLS, INDEX
from .samples import CHANGES

app = FastAPI(title="Federal health AI change gate")
STATIC = Path(__file__).parent / "static"


class ChangeIn(BaseModel):
    title: str = Field(default="Pasted change", max_length=120)
    description: str = Field(default="", max_length=2000)
    code: str = Field(max_length=20000)
    outputs: list[str] = Field(default_factory=list, max_length=5)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "checks": len(CHECKS) + 1, "controls": len(CONTROLS)}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/changes")
def changes() -> list[dict]:
    return CHANGES


@app.post("/api/validate")
def validate(c: ChangeIn) -> dict:
    return validate_change(c.title, c.description, c.code, [o for o in c.outputs if o.strip()])


@app.post("/api/validate/{cid}")
def validate_sample(cid: str) -> dict:
    c = next((x for x in CHANGES if x["id"] == cid), None)
    if c is None:
        raise HTTPException(404, "unknown change")
    return validate_change(c["title"], c["description"], c["code"], c["outputs"])


@app.get("/api/controls/search")
def search(q: str, k: int = 3) -> list[dict]:
    return INDEX.search(q, max(1, min(k, 8)))


@app.get("/api/controls")
def controls() -> list[dict]:
    return [{"id": c.id, "title": c.title, "text": c.text, "fedramp_moderate": c.fedramp_moderate} for c in CONTROLS]


@app.get("/api/selftest")
def selftest() -> dict:
    return self_test()
