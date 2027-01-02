from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import count, facts, review

app = FastAPI(title="Copy check for every color", docs_url=None, redoc_url=None, openapi_url=None)
STATIC = Path(__file__).parent / "static"


class Choice(BaseModel):
    extra: str | None = Field(default=None, max_length=30)


class Approval(Choice):
    checked: dict


def known(extra: str | None) -> str | None:
    if extra is not None and extra not in facts.shirt()["extra_colors"]:
        raise HTTPException(422, "That color is not on the fact sheet.")
    return extra


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.get("/api/facts")
def sheet() -> dict:
    instruction = (facts.DATA.parent / "prompts" / "drafting-instruction.md").read_text()
    return {"today": review.TODAY, "shirt": facts.shirt(), "voice": facts.voice(),
            "shops": list(facts.shops().values()), "recorded": facts.drafts()["recorded"], "instruction": instruction}


@app.post("/api/check")
def run_check(choice: Choice) -> dict:
    return review.run(known(choice.extra))


@app.post("/api/approve")
def approve(approval: Approval) -> dict:
    changed = review.differences(known(approval.extra), approval.checked)
    if changed:
        raise HTTPException(409, f"Not approved: {' and '.join(changed)} {'differ' if len(changed) > 1 else 'differs'} from "
                                 "what was checked. Check the copy again.")
    return review.record(approval.extra, datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"))


@lru_cache
def _count() -> dict:
    return count.run("heldout")


@app.get("/api/count")
def counted() -> dict:
    return _count()


@app.get("/")
def page() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
