from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import repro, sge, sizing
from .samples import SAMPLES

app = FastAPI(title="Grid Engine to Slurm move desk", docs_url=None, redoc_url=None, openapi_url=None)
STATIC = Path(__file__).parent / "static"
MAX_BODY = 100_000


class Move(BaseModel):
    script: str = Field(max_length=20_000)
    history: str = Field("", max_length=30_000)
    use_measured: bool = False


@app.middleware("http")
async def limit_and_headers(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MAX_BODY):
        return JSONResponse({"detail": "request too large"}, status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def bad(field, message):
    return JSONResponse({"detail": [{"loc": ["body", field], "msg": message}]}, status_code=422)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples():
    return SAMPLES


@app.post("/api/move")
def move(m: Move):
    if not m.script.strip():
        return bad("script", "paste a job script")
    try:
        _, _, body = sge.parse(m.script)
        asked = sge.translate(m.script)
        runs = sizing.parse_history(m.history)
    except sge.ScriptError as e:
        return bad("script", str(e))
    except sizing.HistoryError as e:
        return bad("history", str(e))
    req = asked["request"]
    sizes = sizing.suggest(req, runs)
    shown = sge.translate(m.script, sizes) if sizes and m.use_measured else asked
    return {
        "script": shown["script"],
        "rows": shown["rows"],
        "measured": bool(sizes and m.use_measured),
        "checks": repro.checks(body),
        "apptainer": repro.apptainer(body),
        "sizing": {
            "runs": len(runs),
            "needed": sizing.MIN_RUNS,
            "node": sizing.NODE,
            "before": sizing.node_fit(req),
            "after": sizing.node_fit({**req, **sizes}) if sizes else None,
            "gpu": sizing.gpu_note(req, runs),
        },
    }
