"""Nothing is stored: each request carries the visitor's choices, so visitors cannot affect each other."""
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import cases, papers, rules

WEB = Path(__file__).parent / "web"
BOOK = papers.load()
SCORE = cases.score()
app = FastAPI(title="Supplier down: does the plan hold?", docs_url=None, redoc_url=None, openapi_url=None)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Decision(Strict):
    kind: Literal["accept", "test", "second"]
    candidate: str | None = Field(None, max_length=60)
    until: str | None = Field(None, max_length=10)
    reason: str | None = Field(None, max_length=200)


class Determined(Strict):
    answer: Literal["yes", "no"]
    at: str | None = Field(None, max_length=16)


class Run(Strict):
    supplier: str = Field(max_length=60)
    decision: Decision | None = None
    determined: Determined | None = None


def refuse(words: str) -> JSONResponse:
    return JSONResponse({"detail": words}, status_code=422)


@app.exception_handler(rules.RuleError)
def rule_refusal(_: Request, error: rules.RuleError):
    return refuse(str(error))


@app.exception_handler(RequestValidationError)
def bad_request(_: Request, error: RequestValidationError):
    return refuse("That request cannot be read. Check the fields and their length.")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/start")
def start():
    return {
        "tonight": rules.day(rules.TONIGHT),
        "suppliers": [{"name": n, "job": s["job"]} for n, s in BOOK.suppliers.items()],
        "cases": SCORE,
    }


@app.post("/api/run")
def run(body: Run):
    result = rules.run(BOOK, body.model_dump(exclude_none=True))
    names = [result["supplier"], *(a["name"] for a in result["also"])]
    result["papers"] = {n: BOOK.texts[n] for n in [*names, "The bank"]}
    return result


@app.get("/")
def page():
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB), name="static")
