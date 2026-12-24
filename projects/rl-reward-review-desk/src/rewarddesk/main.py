import os
import threading
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import fixes, model, notes
from .review import review
from .spec import MAX_BYTES, SpecError, fingerprint, load_sample, parse_yaml, sample_names, slim, to_yaml, validate

app = FastAPI(title="RL reward review desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))

# One replay at a time keeps the memory of a hostile submission inside one bound.
replay = threading.Lock()


class Work(BaseModel):
    spec: dict
    rulings: Annotated[dict[str, Literal["pass", "fail"]], Field(max_length=400)] = {}
    recorded: str | None = Field(default=None, max_length=64)


class FixRequest(Work):
    finding: str = Field(max_length=200)


class Decision(Work):
    action: Literal["approve", "send_back"]
    submitted: list[dict] = Field(default=[], max_length=20)


class Text(BaseModel):
    yaml: str


@app.exception_handler(SpecError)
def spec_error(_request: Request, e: SpecError):
    return JSONResponse({"detail": str(e)}, 422)


@app.middleware("http")
async def limit_size(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "Send the request with a length"}, 411)
        if int(size) > 3 * MAX_BYTES:
            return JSONResponse({"detail": f"The submission is larger than {MAX_BYTES // 1000} KB"}, 413)
    return await call_next(request)


def opened(spec: dict) -> dict:
    return {"spec": spec, "recorded": fingerprint(spec), "yaml": to_yaml(slim(spec))}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model": bool(model.url())}


@app.get("/api/samples")
def samples() -> list[dict]:
    return [{"name": n, **opened(load_sample(n))} for n in sample_names()]


@app.post("/api/open")
def open_yaml(body: Text) -> dict:
    spec = parse_yaml(body.yaml)
    with replay:
        review(spec, {})
    return opened(spec)


@app.post("/api/yaml")
def as_yaml(body: Work) -> dict:
    return {"yaml": to_yaml(slim(validate(body.spec)))}


@app.post("/api/review")
def do_review(body: Work) -> dict:
    with replay:
        return review(body.spec, body.rulings, body.recorded)


@app.post("/api/fix")
def do_fix(body: FixRequest, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0]

    def chat(system, prompt):
        replay.release()
        try:
            return model.chat(system, prompt, visitor)
        finally:
            replay.acquire()

    with replay:
        return fixes.suggest(body.spec, body.rulings, body.recorded, body.finding, chat if model.url() else None)


@app.post("/api/decide")
def decide(body: Decision) -> dict:
    spec = validate(body.spec)
    submitted = validate({**spec, "checks": body.submitted or spec["checks"]})["checks"]
    with replay:
        result = review(spec, body.rulings, body.recorded)
    if body.action == "approve" and result["findings"]:
        n = len(result["findings"])
        raise HTTPException(409, f"Not approved. {n} problem{'' if n == 1 else 's'} still open: "
                            + "; ".join(f["title"] for f in result["findings"]))
    write = notes.listed if body.action == "approve" else notes.send_back
    return {"action": body.action, "text": write(spec, result, submitted), "yaml": to_yaml(slim(spec))}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
