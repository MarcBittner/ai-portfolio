from pathlib import Path
from typing import Annotated

from fastapi import Body, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from .estate import WORKLOADS
from .exports import EXAMPLES, BadExport, read
from .outputs import imports, plan, runbook
from .rehearse import BY_ID, rehearse

app = FastAPI(title="Provider takeover desk", docs_url=None, redoc_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"
MAX_TEXT = 200_000
Done = Annotated[list[str], Body(max_length=100)]


def error(field: str, message: str, status: int = 400):
    return JSONResponse({"error": {"field": field, "message": message}}, status)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, e: RequestValidationError):
    return error(str(e.errors()[0]["loc"][-1]), e.errors()[0]["msg"], 422)


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/estate")
def estate():
    return [{k: w[k] for k in ("id", "name", "cloud", "runs", "steps")} | {"ties": [t["what"] for t in w["ties"]]} for w in WORKLOADS]


@app.post("/api/rehearse")
def run(done: Done, workload: Annotated[str, Body(max_length=40)]):
    if workload not in BY_ID:
        return error("workload", "Unknown workload.", 404)
    w = BY_ID[workload]
    return rehearse(done) | {"plan": plan(w, done), "runbook": runbook(w), "terraform": imports(w)}


@app.get("/api/example/{cloud}")
def example(cloud: str):
    return EXAMPLES[cloud] if cloud in EXAMPLES else error("cloud", "Choose azure or aws.", 404)


@app.post("/api/access")
def access(text: Annotated[str, Body()], own: Annotated[str, Body(max_length=2000)] = ""):
    if len(text) > MAX_TEXT:
        return error("text", f"Paste at most {MAX_TEXT:,} characters.", 413)
    try:
        return read(text, own)
    except BadExport as e:
        return error("text", str(e))
