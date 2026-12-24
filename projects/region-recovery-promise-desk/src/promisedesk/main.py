"""The web app. It keeps nothing a visitor sends: each request carries its own files."""

import difflib
from functools import lru_cache
from pathlib import Path
from threading import BoundedSemaphore
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, Field

from . import view
from .errors import ReadError
from .fixes import Fix, Patch, options
from .planner import Planner
from .verdict import Result, check

HERE = Path(__file__).parent
MOST_CHARACTERS = 150_000
MOST_BYTES = 1_000_000
FILE_NAMES = {"terraform": "main.tf", "manifests": "manifests.yaml", "recovery": "recovery.yaml"}
SAMPLE = {key: (HERE / "sample" / name).read_text() for key, name in FILE_NAMES.items()}

Text = Annotated[str, Field(max_length=MOST_CHARACTERS), AfterValidator(lambda text: text.replace("\r\n", "\n"))]
planning = BoundedSemaphore(2)
app = FastAPI(title="Region recovery promise desk")


class Files(BaseModel):
    terraform: Text
    manifests: Text
    recovery: Text
    people: int | None = Field(None, ge=1, le=20)

    def check(self) -> Result:
        return check(self.terraform, self.manifests, self.recovery, self.people)


class PlanRequest(Files):
    engineer_days: float = Field(ge=0, le=1000, allow_inf_nan=False)
    usd_per_month: float = Field(ge=0, le=1e9, allow_inf_nan=False)


class ApplyRequest(Files):
    fixes: list[str] = Field(min_length=1, max_length=100)


@app.exception_handler(ReadError)
def unreadable(_: Request, error: ReadError) -> JSONResponse:
    return JSONResponse({"detail": str(error), "file": error.file, "line": error.line}, 422)


@app.exception_handler(RequestValidationError)
def wrong_request(_: Request, error: RequestValidationError) -> JSONResponse:
    """Without the input, which the default answer would send back whole."""
    problems = []
    for e in error.errors():
        where = ".".join(str(p) for p in e["loc"][1:]) or "request"
        long = e["type"] == "string_too_long" and where in FILE_NAMES
        said = f"at most {MOST_CHARACTERS:,} characters" if long else e["msg"]
        problems.append(f"{FILE_NAMES.get(where, where)}: {said}")
    return JSONResponse({"detail": ". ".join(problems)}, 422)


@app.middleware("http")
async def limit_size(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            return JSONResponse({"detail": "The request has no Content-Length."}, 411)
        if int(length) > MOST_BYTES:
            return JSONResponse({"detail": f"At most {MOST_CHARACTERS:,} characters in each file."}, 413)
    return await call_next(request)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def sample() -> dict:
    return SAMPLE


@app.post("/api/check")
def check_files(files: Files) -> dict:
    return view.check(files.check())


def _planner(files: Files) -> tuple[Planner, list[Fix]]:
    result = files.check()
    fixes = options(result, files.manifests)
    return Planner(result, fixes, result.people), fixes


@lru_cache(maxsize=4)
def _sample_planner(people: int | None) -> tuple[Planner, list[Fix]]:
    return _planner(Files(**SAMPLE, people=people))


@app.post("/api/plan")
def plan(files: PlanRequest) -> dict:
    with planning:
        if {key: getattr(files, key) for key in SAMPLE} == SAMPLE:
            planner, fixes = _sample_planner(files.people)
        else:
            planner, fixes = _planner(files)
        found = planner.plan(files.engineer_days, files.usd_per_month)
        chosen = found.best.fixes
        added = {
            f.id: planner.measure([*(c for c in chosen if c.group != f.group), f]) for f in fixes if f not in chosen
        }
    budget = (files.engineer_days, files.usd_per_month)
    return view.plan(found, fixes, added, budget, planner.result.settings.lost_region)


@app.post("/api/apply")
def apply(files: ApplyRequest) -> dict:
    result = files.check()
    known = {f.id: f for f in options(result, files.manifests)}
    wanted = dict.fromkeys(files.fixes)
    missing = [i for i in wanted if i not in known]
    if missing:
        raise HTTPException(409, f"These files have no open gap for: {', '.join(missing)}. Make a new plan first.")
    chosen = [known[i] for i in wanted]
    if len({f.group for f in chosen}) != len(chosen):
        raise HTTPException(409, "Two of these changes close the same gap. Take one of them.")
    patch = Patch(result, files.manifests, files.recovery)
    for fix in chosen:
        fix.write(patch)
    after = {"terraform": patch.terraform(), "manifests": patch.manifests, "recovery": patch.recovery}
    diffs = []
    for key, name in FILE_NAMES.items():
        before = getattr(files, key).splitlines()
        lines = list(difflib.unified_diff(before, after[key].splitlines(), f"a/{name}", f"b/{name}", lineterm="", n=2))
        if lines:
            diffs.append({"file": name, "text": "\n".join(lines)})
    again = check(tf=after["terraform"], manifests=after["manifests"], recovery=after["recovery"],
                  people=files.people)  # fmt: skip
    return {"files": after, "diffs": diffs, "result": view.check(again)}


@app.get("/")
def page() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")


app.mount("/", StaticFiles(directory=HERE / "static"), name="static")
