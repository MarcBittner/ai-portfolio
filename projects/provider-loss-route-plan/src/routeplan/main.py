import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import catalog, desk, probe
from .contract import Recording, check

app = FastAPI(title="Provider loss route plan", docs_url=None, redoc_url=None, openapi_url=None)
cap = probe.DayCap(int(os.environ.get("LLM_DAY_CAP", "200")))
MAX_BODY = 1_500_000


@app.middleware("http")
async def guard(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"detail": "That is over 1.5 MB. Send fewer routes or shorter recordings."}, 413)
    reply = await call_next(request)
    if request.url.path.startswith("/api/"):
        reply.headers["Cache-Control"] = "private, no-store"
    return reply


@app.exception_handler(desk.BadCatalog)
async def bad_catalog(_, error):
    return JSONResponse({"detail": str(error)}, 422)


@app.exception_handler(ArithmeticError)
async def no_plan(_, error):
    return JSONResponse({"detail": "No plan could be worked out from these numbers. Check limits, prices and traffic."}, 422)


@app.exception_handler(RequestValidationError)
async def bad_request(_, error: RequestValidationError):
    first = error.errors()[0]
    where = " › ".join(str(x) for x in first["loc"][1:])
    return JSONResponse({"detail": f"{where or 'request'}: {first['msg']}."}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/desk")
def view(state: desk.State):
    return desk.desk(state)


@app.post("/api/order")
def order(state: desk.State):
    return desk.order(state)


@app.post("/api/config")
def config(state: desk.State):
    return desk.config(state)


@app.post("/api/check")
def read(recording: Recording):
    return check(recording)


@app.post("/api/probe")
async def live():
    """A live answer when a model is connected, else the sample recording that breaks tool calls. The reply says which."""
    why = "No model is connected"
    if probe.configured():
        try:
            if not cap.take():
                raise probe.Unavailable
            got = await probe.record()
            result = check(got)
            # Nobody counted the tokens that were sent, so the bill cannot be judged.
            result["findings"] = [f for f in result["findings"] if f["name"] not in ("Token count", "Cache price")]
            return {"live": True, "recording": got, "result": result,
                    "why": "This is the connected model’s own answer, recorded just now. Its bill is not checked."}
        except probe.Unavailable:
            why = "The connected model did not answer"
    got = Recording(**catalog.recordings()["recorded"]["Corvid"])
    return {"live": False, "recording": got, "result": check(got), "why": f"{why}, so this is Corvid’s sample recording."}


@app.get("/api/sample")
def sample():
    return catalog.sample()


dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
