from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .check import down_cells, table
from .fixes import findings
from .model import MAX_CHARS, BadInput, read
from .sample import sample

app = FastAPI(title="Service address desk", docs_url=None, redoc_url=None, openapi_url=None)
STATIC = Path(__file__).parent / "static"


class Files(BaseModel):
    cluster: str = Field(max_length=MAX_CHARS)
    routers: str = Field(max_length=MAX_CHARS)
    dns: str = Field(max_length=MAX_CHARS)


class Fix(Files):
    fix: str = Field(max_length=200)


@app.exception_handler(BadInput)
def bad_input(_, e: BadInput):
    return JSONResponse({"box": e.box, "error": str(e)}, status_code=422)


def report(files: dict) -> dict:
    model = read(files)
    result = table(model)
    now = down_cells(result)
    found = []
    for f in findings(model):
        apply = f.pop("apply")
        if apply:
            after = down_cells(table(read(apply(files))))
            f["fix"]["effect"] = now - after
        found.append(f)
    found.sort(key=lambda f: -(f["fix"]["effect"] if f["fix"] else 0))
    total = len(result["scenarios"]) * len(result["services"])
    return {**result, "findings": found, "down": now, "cases": total, "unread": model["unread"]}


@app.get("/")
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def get_sample():
    return sample()


@app.post("/api/check")
def post_check(files: Files):
    return report(files.model_dump())


@app.post("/api/fix")
def post_fix(body: Fix):
    files = body.model_dump(exclude={"fix"})
    for f in findings(read(files)):
        if f["fix"] and f["fix"]["id"] == body.fix:
            return f["apply"](files)
    raise HTTPException(404, "that finding is no longer there: check again")
