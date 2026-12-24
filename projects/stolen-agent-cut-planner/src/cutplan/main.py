"""HTTP layer. Nothing is stored: the browser sends the files and the choices each time."""
import json
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .handover import bundle, files
from .load import BadInput, load
from .plan import Ask, plan

HERE = Path(__file__).parent
MAX_BODY = 2_500_000
SAMPLE = {"iam": "iam.json", "cluster": "cluster.yaml", "log": "access.csv", "inventory": "inventory.yaml"}

app = FastAPI(title="Stolen agent cut planner", docs_url=None, redoc_url=None)


class Asked(BaseModel):
    iam: str
    cluster: str
    log: str
    inventory: str
    stolen: list[str] | None = Field(None, max_length=300)
    window: int = Field(30, ge=1, le=1100)
    days: float = Field(10, ge=0, le=1000, allow_inf_nan=False)
    approvals: float = Field(2, ge=0, le=1000, allow_inf_nan=False)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"errors": ["The request has no length."]}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"errors": ["The files are too long together. Send at most 2.5 MB."]}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store" if request.url.path.startswith("/api") else "no-cache"
    return response


@app.exception_handler(BadInput)
async def bad_input(_, exc: BadInput):
    return JSONResponse({"errors": [str(exc)]}, 422)


@app.exception_handler(RequestValidationError)
async def bad_request(_, exc: RequestValidationError):
    return JSONResponse({"errors": [f"{' '.join(map(str, e['loc'][1:])) or 'The request'}: {e['msg']}."
                                    for e in exc.errors()[:6]]}, 422)


def run(asked: Asked):
    world = load(asked.iam, asked.cluster, asked.log, asked.inventory)
    risky = sorted(w.name for w in world.workloads.values() if w.reads_untrusted)
    stolen = risky if asked.stolen is None else sorted(set(asked.stolen))
    got = plan(world, Ask(frozenset(stolen), asked.window, asked.days, asked.approvals))
    got["workloads"] = [{"name": w.name, "kind": w.kind, "account": w.account, "reads": w.reads_untrusted}
                        for w in sorted(world.workloads.values(), key=lambda w: (not w.reads_untrusted, w.name))]
    got["stolen"] = stolen
    return world, got


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return {**{k: (HERE / "sample" / v).read_text() for k, v in SAMPLE.items()},
            "stolen": None, "window": 30, "days": 10, "approvals": 2}


@app.post("/api/plan")
def post_plan(asked: Asked):
    return {k: v for k, v in run(asked)[1].items() if not k.startswith("_")}


@app.post("/api/handover")
def post_handover(asked: Asked):
    world, got = run(asked)
    if not got["changes"]:
        return JSONResponse({"errors": ["The plan has no change, so there is nothing to hand over."]}, 409)
    choice = {"stolen": got["stolen"], "window": asked.window, "days": asked.days, "approvals": asked.approvals}
    parts = files(world, got, choice, datetime.now(UTC).isoformat(timespec="seconds"))
    return Response(bundle(parts), media_type="application/zip", headers={"X-Files": json.dumps(sorted(parts))})


@app.get("/")
def index():
    return FileResponse(HERE / "web/index.html")


app.mount("/", StaticFiles(directory=HERE / "web"))
