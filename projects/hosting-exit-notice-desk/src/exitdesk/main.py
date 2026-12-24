import os
from functools import cache
from pathlib import Path
from threading import BoundedSemaphore

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ValidationError

from .csvio import ImportProblem, environments_csv, finished_csv, read_environments, read_finished
from .decision import decide, improve
from .model import Plan
from .sample import SAMPLE

MAX_BODY = 200_000
app = FastAPI(title="Hosting exit notice desk")
# Threads fighting over one small processor make every visitor slower than taking turns does.
busy = BoundedSemaphore(1)


class BodyLimit:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        body = b""
        more = True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return None
            body += message.get("body", b"")
            more = message.get("more_body", False)
            if len(body) > MAX_BODY:
                answer = JSONResponse({"errors": ["That is more than 200 KB. Send only the plan."]}, 413)
                return await answer(scope, receive, send)
        given = False

        async def replay():
            nonlocal given
            if given:
                return await receive()
            given = True
            return {"type": "http.request", "body": body, "more_body": False}

        return await self.app(scope, replay, send)


app.add_middleware(BodyLimit)


def sentences(problem: ValidationError | RequestValidationError, body) -> list[str]:
    out = []
    for error in problem.errors()[:20]:
        path = [p for p in error["loc"] if p != "body"]
        node, names = body, []
        for part in path:
            try:
                node = node[part]
            except (KeyError, IndexError, TypeError):
                node = None
            if isinstance(part, int):
                named = isinstance(node, dict) and node.get("name")
                names[-1:] = [str(named) if named else f"{names[-1] if names else 'item'} {part + 1}"]
            else:
                names.append(str(part).replace("_", " "))
        text = error["msg"].removeprefix("Value error, ")
        out.append(f"{', '.join(map(str, names))}: {text}" if names else text[0].upper() + text[1:])
    return out


@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, problem: RequestValidationError):
    return JSONResponse({"errors": sentences(problem, problem.body)}, 422)


class ImportRequest(BaseModel):
    plan: Plan
    environments_csv: str | None = None
    finished_csv: str | None = None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def sample():
    return SAMPLE


@cache
def sample_answer():
    return decide(Plan.model_validate(SAMPLE))


@app.post("/api/decide")
def post_decide(plan: Plan):
    with busy:
        return sample_answer() if plan == Plan.model_validate(SAMPLE) else decide(plan)


@app.post("/api/improve")
def post_improve(plan: Plan):
    with busy:
        return improve(plan)


@app.post("/api/export")
def post_export(plan: Plan):
    return {"environments_csv": environments_csv(plan), "finished_csv": finished_csv(plan)}


@app.post("/api/import")
def post_import(request: ImportRequest):
    raw = request.plan.model_dump()
    try:
        if request.environments_csv is not None:
            raw["environments"] = read_environments(request.environments_csv)
        if request.finished_csv is not None:
            raw["finished"] = read_finished(request.finished_csv)
        return Plan.model_validate(raw)
    except ImportProblem as problem:
        return JSONResponse({"errors": problem.errors}, 422)
    except ValidationError as problem:
        return JSONResponse({"errors": sentences(problem, raw)}, 422)


dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
