import os
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, StringConstraints

from .files import edits_csv, transform
from .plan import make_plan
from .tables import Refused

HERE = Path(__file__).parent
DIST = Path(os.environ.get("WEB_DIST", HERE.parent.parent / "web" / "dist"))
MAX_BODY = 1_500_000
app = FastAPI(title="Object edit key rescue", docs_url=None, redoc_url=None, openapi_url=None)

Text = Annotated[str, StringConstraints(max_length=700_000)]
Name = Annotated[str, StringConstraints(max_length=100)]


class PlanRequest(BaseModel):
    builds: Text
    edits: Text
    late: Text = ""
    old_key: Name
    columns: list[Name] = Field(default_factory=list, max_length=5)
    wins: dict[Name, Literal["edit", "row", "column"]] = Field(default_factory=dict, max_length=50)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit() or int(length) > MAX_BODY:
            return JSONResponse({"error": "That is more text than this demo takes (1.5 MB)."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


@app.exception_handler(Refused)
async def refused(_: Request, e: Refused):
    return JSONResponse({"error": str(e)}, 422)


@app.exception_handler(RequestValidationError)
async def malformed(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = ".".join(str(x) for x in first["loc"][1:])[:80] or "body"
    if first["type"] == "string_too_long":
        return JSONResponse({"error": f"The text for {where} is too long. The limit is 700,000 characters."}, 422)
    return JSONResponse({"error": f"This part of the request cannot be used: {where}."}, 422)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample/{name}")
def sample(name: Literal["number", "hash"]):
    return {k: (HERE / "samples" / f"{name}-{k}.csv").read_text() for k in ("builds", "edits", "late")} | {"old_key": "line_key"}


@app.post("/api/plan")
def plan(q: PlanRequest):
    p = make_plan(q.builds, q.edits, q.late, q.old_key.strip(), q.columns, q.wins)
    if p["verdict"] == "ready":
        own = [x["name"] for x in p["properties"] if x["in_source"] and x["choice"] == "column"]
        p["files"] = {"transform.py": transform(q.old_key.strip(), q.columns, own), "edits_to_apply.csv": edits_csv(p["apply"])}
    return p


@app.get("/{path:path}")
def page(path: str):
    if path.startswith("api/"):
        return JSONResponse({"error": "There is no such address."}, 404)
    target = (DIST / path).resolve()
    if path and target.is_file() and target.is_relative_to(DIST.resolve()):
        return FileResponse(target, headers={"cache-control": "public, max-age=31536000, immutable"} if path.startswith("assets/") else {})
    if not (DIST / "index.html").is_file():
        return JSONResponse({"error": "The page is not built. Run npm run build in web."}, 404)
    return FileResponse(DIST / "index.html", headers={"cache-control": "no-cache"})
