from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from claimdesk import review
from claimdesk.data import ANSWERS

PAGE = Path(__file__).parent / "static" / "index.html"
app = FastAPI(title="Answer claim review desk")


class Mark(BaseModel):
    label: str = Field("", max_length=20)
    severity: str = Field("", max_length=20)
    note: str = Field("", max_length=600)


class Review(BaseModel):
    answer_id: str = Field(max_length=40)
    marks: dict[str, Mark] = Field(max_length=10)


def refused(field, message):
    return JSONResponse({"error": {"field": field, "message": message}}, status_code=422)


@app.exception_handler(review.Invalid)
def invalid(_: Request, e: review.Invalid):
    return refused(e.field, str(e))


@app.exception_handler(RequestValidationError)
def malformed(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    return refused(".".join(str(p) for p in first["loc"][1:]) or "body", first["msg"])


@app.middleware("http")
async def headers(request: Request, call_next):
    r = await call_next(request)
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Cache-Control"] = "no-store"
    return r


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/answers")
def answers():
    return [review.public(a) for a in ANSWERS]


@app.post("/api/checks/{claim_id}")
def check(claim_id: str):
    return {"lines": review.run_check(claim_id)}


@app.post("/api/reviews")
def reviews(body: Review):
    return review.score(body.answer_id, {k: v.model_dump() for k, v in body.marks.items()})
