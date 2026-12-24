"""HTTP layer. Nothing is kept between requests: the browser sends its choices, and uploads stay in memory."""

from __future__ import annotations

import threading
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .estate import Estate, HclError, load
from .gate import Decision, analyse
from .package import bundle, fix_text, procedure
from .plan import Plan, PlanError, parse_plan

HERE = Path(__file__).parent
SAMPLE = HERE / "sample"
MAX_BODY = 6_000_000
MAX_FILES = 200
MAX_HCL = 60_000

app = FastAPI(title="Terraform module bump desk")
one_upload_at_a_time = threading.Lock()


class Choice(BaseModel):
    pairs: dict[str, str] = Field(default_factory=dict)
    pins: list[str] = Field(default_factory=list)
    accepted: list[str] = Field(default_factory=list)


class Work(BaseModel):
    # Without files the recorded sample is used.
    files: dict[str, str] | None = None
    decisions: dict[str, Choice] = Field(default_factory=dict)
    replanned: dict[str, str] = Field(default_factory=dict)
    replanFiles: dict[str, str] = Field(default_factory=dict)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = 0
        chunks = []
        async for chunk in request.stream():
            size += len(chunk)
            if size > MAX_BODY:
                return JSONResponse({"detail": "The files are larger than 6 MB together. Send fewer units."}, 413)
            chunks.append(chunk)
        request._body = b"".join(chunks)
    return await call_next(request)


@lru_cache(1)
def sample_files() -> dict[str, str]:
    first = SAMPLE / "first"
    return {str(p.relative_to(first)): p.read_text() for p in sorted(first.rglob("*")) if p.is_file()}


@lru_cache(1)
def sample_estate() -> Estate:
    return load(sample_files())


@lru_cache(32)
def recorded(unit: str, fingerprint: str) -> Plan | None:
    wanted = f"{unit.rpartition('/')[2]}.{fingerprint}.json"
    path = next((p for p in (SAMPLE / "replan").iterdir() if p.name == wanted), None)
    return parse_plan(path.read_text()) if path else None


def run(work: Work) -> dict:
    decisions = {k: Decision(**v.model_dump()) for k, v in work.decisions.items()}
    if work.files is None:
        result = analyse(sample_estate(), decisions, work.replanned, recorded)
    else:
        if len(work.files) > MAX_FILES:
            raise HTTPException(413, f"More than {MAX_FILES} files. Send only plans and terragrunt.hcl files.")
        if any(len(t) > MAX_HCL for p, t in work.files.items() if not p.endswith(".json")):
            raise HTTPException(413, "A terragrunt.hcl file is larger than 60 KB.")
        with one_upload_at_a_time:
            try:
                plans = {u: parse_plan(t) for u, t in work.replanFiles.items()}
                result = analyse(load(work.files), decisions, work.replanned, 
                                 lambda unit, mark: plans.get(unit) if work.replanned.get(unit) == mark else None)
            except (PlanError, HclError) as error:
                raise HTTPException(422, str(error)) from error
            except (KeyError, TypeError, AttributeError, ValueError, IndexError, RecursionError) as error:
                raise HTTPException(422, "A file has the outline of a plan, but not the content Terraform "
                                         "writes. Export it again with `terragrunt show -json`.") from error
    for unit in result["units"].values():
        unit["fix"] = fix_text(unit)
    return result | {"source": "sample" if work.files is None else "upload", "replanned": work.replanned}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample-plan")
def sample_plan() -> dict:
    """One recorded plan, so that a reader can edit it and see the advice change."""
    return {"name": "network.json", "text": sample_files()["prod/network/tfplan.json"]}


@app.post("/api/analyse")
def analyse_work(work: Work) -> JSONResponse:
    return JSONResponse(run(work))


@app.post("/api/replan")
def replan(work: Work) -> JSONResponse:
    """One round: every unit whose dependencies are cleared gets its recorded Terraform run."""
    if work.files is not None:
        raise HTTPException(409, "Terraform does not run here. Plan your own units again and add the new plan files.")
    ready = {p: u["fingerprint"] for p, u in run(work)["units"].items() if u["canReplan"]}
    if not ready:
        raise HTTPException(409, "No unit is ready. Answer the open question, or change a held unit first.")
    return JSONResponse(run(work.model_copy(update={"replanned": work.replanned | ready})))


@app.post("/api/package")
def package(work: Work) -> Response:
    return Response(bundle(run(work)), media_type="application/zip",
                    headers={"content-disposition": 'attachment; filename="module-release.zip"'})


@app.post("/api/procedure")
def method_of_procedure(work: Work) -> dict:
    return {"text": procedure(run(work))}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html", headers={"cache-control": "no-cache"})


app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
