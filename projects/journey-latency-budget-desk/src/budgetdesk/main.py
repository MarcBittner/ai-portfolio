import json
import os
import threading
from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from . import record, rules, sample, standards
from .traces import BadInput, parse

MAX_TRACES = 5_000_000
MAX_BYTES = 9_000_000  # a trace file grows when its quotes are escaped inside the request
LARGE = 300_000
MAX_LARGE = 4  # large requests held at once; one is worked on at a time, so memory stays bounded
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))

app = FastAPI(title="Journey latency budget desk", docs_url="/docs", redoc_url=None)


@app.exception_handler(BadInput)
async def bad_input(_, e: BadInput):
    return JSONResponse({"error": str(e)}, 422)


class Busy(Exception):
    pass


@app.exception_handler(Busy)
async def busy(_, __):
    return JSONResponse({"error": "Several large trace files are being read right now. Try again in a few seconds."}, 429)


class Slots:
    held = 0
    one_at_a_time = threading.Lock()


async def _read(request: Request, data: bytearray) -> bool:
    """Fill data; True when a slot for large requests was taken and must be given back."""
    large = False
    try:
        async for chunk in request.stream():
            data += chunk
            if len(data) > MAX_BYTES:
                raise BadInput(f"That is more than {MAX_TRACES // 1_000_000} MB. Send a shorter period or a sample.")
            if len(data) > LARGE and not large:
                if Slots.held >= MAX_LARGE:
                    raise Busy
                Slots.held += 1
                large = True
    except BaseException:
        Slots.held -= large
        raise
    return large


def _body(data: bytearray) -> dict:
    try:
        body = json.loads(data)
    except (ValueError, RecursionError):
        body = None
    if not isinstance(body, dict):
        raise BadInput("Send a JSON object with standards, changes and, for your own data, traces.")
    for key in ("traces", "standards"):
        if body.get(key) is not None and not isinstance(body[key], str):
            raise BadInput(f"{key} must be text.")
    if len(body.get("traces") or "") > MAX_TRACES:
        raise BadInput(f"The traces are over {MAX_TRACES // 1_000_000} MB. Send a shorter period or a sample.")
    return body


def _load(body: dict):
    text = body.get("traces")
    traces, skipped = parse(sample.traces_text() if text is None else text)
    if not traces:
        raise BadInput("No request in this export can be used: " + "; ".join(f"{n} because {w}"
                                                                          for w, n in skipped.items()) + ".")
    return traces, skipped


def _standards(body: dict) -> standards.Standards:
    text = body.get("standards")
    return standards.load(sample.standards_text() if text is None else text)


def _evaluate(body: dict) -> dict:
    traces, skipped = _load(body)
    found = _standards(body)
    return rules.evaluate(traces, found, body.get("changes") or []) | {"skipped": skipped}


def _search(body: dict) -> dict:
    return rules.search(_load(body)[0], _standards(body))


def _starter(body: dict) -> dict:
    return {"standards": rules.starter(_load(body)[0])}


async def _run(request: Request, work: Callable[[dict], dict]) -> Response:
    # json.dumps here, not the framework's encoder: the answer is plain data and can be large.
    data = bytearray()
    large = await _read(request, data)

    def answer() -> str:
        if not large:
            return json.dumps(work(_body(data)))
        with Slots.one_at_a_time:
            return json.dumps(work(_body(data)))

    try:
        return Response(await run_in_threadpool(answer), media_type="application/json")
    finally:
        Slots.held -= large


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/api/sample/standards")
def sample_standards():
    return Response(sample.standards_text(), media_type="text/yaml")


@app.get("/api/sample/traces")
def sample_traces():
    return Response(sample.traces_text(), media_type="application/json",
                    headers={"content-disposition": 'attachment; filename="sample-traces.json"'})


@app.post("/api/analyse")
async def analyse(request: Request):
    return await _run(request, _evaluate)


@app.post("/api/search")
async def find_plan(request: Request):
    return await _run(request, _search)


@app.post("/api/starter")
async def starter(request: Request):
    return await _run(request, _starter)


@app.post("/api/record")
async def write_record(request: Request):
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()[:64]

    def work(body: dict) -> dict:
        result = _evaluate(body)
        note = record.note(result, visitor)
        return {"note": note, "markdown": record.markdown(result, note["text"]), "verdict": result["verdict"]}

    return await _run(request, work)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
