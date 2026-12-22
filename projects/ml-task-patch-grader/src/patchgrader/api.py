from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from patchgrader.grader import catalog, grade

app = FastAPI(title="ML task patch grader")
PAGE = Path(__file__).parent / "web" / "index.html"


class GradeRequest(BaseModel):
    task: str
    patch: str
    value: float | None = None


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/tasks")
def tasks():
    return catalog()


@app.post("/api/grade")
def grade_patch(req: GradeRequest):
    try:
        return grade(req.task, req.patch, req.value)
    except KeyError as err:
        raise HTTPException(404, f"unknown task or patch: {err}") from err
