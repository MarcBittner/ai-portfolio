import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .checks import apply_fix
from .conf import parse, short_name
from .models import ConfRequest, FixRequest, ReadingRequest, Scenario
from .note import work_note
from .plan import Planner, assess
from .reading import take_reading
from .sample import sample

MAX_BODY = 3_000_000
NAMES = {"title": "The incident name", "east_name": "The name of the failing site",
         "west_name": "The name of the standby site", "label": "The name of a service"}

app = FastAPI(title="Fail Over or Hold Desk")


class BodyLimit:
    """Counts bytes as they arrive, so a request without a length is limited too."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        chunks, size, more = [], 0, True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return None
            chunks.append(message.get("body", b""))
            size += len(chunks[-1])
            more = message.get("more_body", False)
            if size > MAX_BODY:
                answer = JSONResponse({"detail": "Too large. Send at most 3 MB for both configurations."}, 413)
                return await answer(scope, receive, send)
        body = b"".join(chunks)
        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}

        return await self.app(scope, replay, send)


app.add_middleware(BodyLimit)


@app.exception_handler(RequestValidationError)
async def explain(_: Request, exc: RequestValidationError):
    first = exc.errors()[0]
    loc = [str(p) for p in first["loc"] if p != "body"]
    if loc and loc[-1] in NAMES and first["type"] == "string_too_short":
        return JSONResponse({"detail": f"{NAMES[loc[-1]]} is empty. Fill it in under Services and configurations."}, 422)
    where = ".".join(loc)
    return JSONResponse({"detail": f"{where}: {first['msg']}" if where else first["msg"]}, 422)


@app.exception_handler(ValueError)
async def refuse(_: Request, exc: ValueError):
    return JSONResponse({"detail": str(exc)}, 422)


@app.exception_handler(OverflowError)
async def out_of_range(_: Request, __: OverflowError):
    return JSONResponse({"detail": "A date or number is outside the range that can be planned."}, 422)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> Scenario:
    return sample()


@app.post("/api/assess")
def post_assess(scenario: Scenario) -> dict:
    result = assess(scenario)
    return result | {"note": work_note(scenario, result)}


@app.post("/api/fix")
def post_fix(body: FixRequest) -> dict:
    planner = Planner(body.scenario)
    for c in planner.checks(body.scenario.repair).values():
        for fix in c.fixes:
            if fix.id == body.fix_id:
                conf, line = apply_fix(planner.east, planner.west, fix)
                return {"west_conf": conf.render(), "line": line, "title": fix.title}
    raise HTTPException(409, "That fix is no longer needed or no longer possible. The plan was worked out again.")


@app.post("/api/reading")
def post_reading(body: ReadingRequest) -> dict:
    return take_reading(body.scenario, body.service, body.minutes, body.connected, body.failing_pct)


@app.post("/api/virtuals")
def post_virtuals(body: ConfRequest) -> dict:
    return {"virtuals": sorted(short_name(n) for k, n in parse(body.conf).objects if k == "ltm virtual")}


web = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if web.is_dir():
    app.mount("/", StaticFiles(directory=web, html=True))
