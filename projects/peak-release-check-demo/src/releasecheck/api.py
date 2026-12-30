from datetime import datetime
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .checks import BadInput, check_migration, check_tasks, release_time
from .watch import call

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Peak Release Check", docs_url=None, redoc_url=None, openapi_url=None)


class Release(BaseModel):
    migration: str = Field(max_length=20000)
    tasks_before: str = Field(default="", max_length=20000)
    tasks_after: str = Field(default="", max_length=20000)
    when: datetime


class Watch(BaseModel):
    expected: list[int] = Field(min_length=1, max_length=36)
    actual: list[int] = Field(min_length=1, max_length=36)


def _error(field, message):
    return JSONResponse({"field": field, "error": message}, status_code=422)


@app.exception_handler(BadInput)
def bad_input(_, e):
    return _error(e.field, str(e))


@app.exception_handler(RequestValidationError)
def invalid(_, e):
    first = e.errors()[0]
    field = next((p for p in first["loc"][1:] if isinstance(p, str)), "request")
    return _error(field, f"{field}: {first['msg']}.")


@app.post("/api/check")
def check(r: Release):
    before, after, migration = r.tasks_before.strip(), r.tasks_after.strip(), r.migration.strip()
    if not migration and not before and not after:
        raise BadInput("migration", "Paste a migration or a task change first.")
    if bool(before) != bool(after):
        raise BadInput("tasks_after" if before else "tasks_before", "Paste the task code both before and after the change.")
    findings = [{**f, "source": "migration"} for f in check_migration(r.migration)]
    findings += [{**f, "source": "tasks"} for f in check_tasks(r.tasks_before, r.tasks_after)]
    timing = release_time(r.when.replace(tzinfo=None))
    verdict = "split" if findings else "go" if timing["ok"] else "move"
    return {"verdict": verdict, "findings": findings, "timing": timing}


@app.post("/api/watch")
def watch(w: Watch):
    for name, values in (("expected", w.expected), ("actual", w.actual)):
        if any(v < 0 or v > 100000 for v in values) or (name == "expected" and 0 in values):
            raise BadInput(name, f"{name}: use whole booking counts from {1 if name == 'expected' else 0} to 100000.")
    if len(w.actual) > len(w.expected):
        raise BadInput("actual", f"actual: at most {len(w.expected)} figures, one for each usual figure.")
    return call(w.expected, w.actual)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
