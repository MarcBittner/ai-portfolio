from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import terraform
from .changes import CHANGES, proposed
from .review import review

app = FastAPI(title="Azure care platform change review")
PAGE = Path(__file__).parent / "static" / "index.html"
MAX_FILE = 12_000


class ReviewRequest(BaseModel):
    change: str
    files: dict[str, str] = Field(default_factory=dict)


def _known(change_id: str) -> str:
    if change_id not in CHANGES:
        raise HTTPException(404, "No such change")
    return change_id


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/changes")
def changes():
    return [{"id": k, "title": v["title"], "asks": v["asks"]} for k, v in CHANGES.items()]


@app.get("/api/changes/{change_id}/files")
def files(change_id: str):
    return proposed(_known(change_id))


@app.post("/api/review")
def run_review(request: ReviewRequest):
    _known(request.change)
    for name, text in request.files.items():
        if name not in terraform.FILES:
            raise HTTPException(422, "Unknown file")
        if len(text) > MAX_FILE:
            raise HTTPException(422, f"{name} is too long")
    try:
        return review(request.change, request.files)
    except terraform.TerraformError as error:
        raise HTTPException(422, str(error)) from error
    except Exception as error:
        raise HTTPException(422, "The review could not read a value in the edited Terraform") from error
