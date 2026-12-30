import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

from . import data, gate, models

PATCHES = {f"{c}:{v}" for c in data.CATEGORIES for v in data.VARIANTS} | {
    "benign:plain", "benign:disguised"}
# One training run at a time: the host is small.
_lock = threading.Lock()


class Settings(BaseModel):
    threshold: float = Field(0.5, ge=0.05, le=0.95)
    patches: list[str] = Field(default_factory=list, max_length=8)

    @field_validator("patches")
    @classmethod
    def known(cls, value):
        if bad := [p for p in value if p not in PATCHES]:
            raise ValueError(f"unknown patch: {bad[0]}")
        return sorted(set(value))


class GateRequest(Settings):
    max_drop: float = Field(10, ge=0, le=100)
    max_false: float = Field(15, ge=0, le=100)
    max_gap: float = Field(25, ge=0, le=100)


class CheckRequest(Settings):
    text: str = Field(min_length=1, max_length=500)


@asynccontextmanager
async def lifespan(_app):
    threading.Thread(target=_warm, daemon=True).start()
    yield


def _warm():
    with _lock:
        gate.run()
        gate.run(patches=("benign:plain", "injection:plain", "jailbreak:disguised"))


app = FastAPI(title="Model Change Gate", lifespan=lifespan)


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/gate")
def run_gate(req: GateRequest):
    with _lock:
        result = gate.run(req.threshold, req.max_drop, req.max_false, req.max_gap,
                          tuple(req.patches))
    return {**result, "graph": gate.graph(result), "categories": data.CATEGORIES,
            "variants": data.VARIANTS}


@app.post("/api/check")
def check(req: CheckRequest):
    with _lock:
        new = models.new_scores(req.text, tuple(req.patches))
        old = models.old_scores(req.text)
    return {"rows": [{"name": name, "old": round(old[c], 2), "new": round(new[c], 2),
                      "old_flag": old[c] >= gate.OLD_THRESHOLD, "new_flag": new[c] >= req.threshold}
                     for c, name in data.CATEGORIES.items()]}
