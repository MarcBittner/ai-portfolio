from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .plan import TASK_IDS, state

app = FastAPI(title="Standalone ERP cutover desk")
INDEX = Path(__file__).parent / "static" / "index.html"


class Choices(BaseModel):
    fixes: set[str] = Field(default_factory=set, max_length=20)
    delays: dict[str, int] = Field(default_factory=dict, max_length=20)
    removed: bool = False


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(INDEX)


@app.post("/api/state")
def get_state(c: Choices):
    bad = [k for k, v in c.delays.items() if k not in TASK_IDS or not 0 <= v <= 48]
    if bad:
        raise HTTPException(422, [{"loc": ["body", "delays"], "msg": "unknown task or delay outside 0 to 48 hours", "type": "value_error"}])
    return state(c.fixes, c.delays, c.removed)
