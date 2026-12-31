"""REST API and the one-page UI."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from dealjacket import __version__, check, guides, llm, model
from dealjacket.data import AS_OF, BY_ID, CASES
from dealjacket.store import Store

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="deal-jacket-check", version=__version__)
store = Store()


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, exc: RequestValidationError) -> JSONResponse:
    e = exc.errors()[0]
    field = ".".join(str(x) for x in e["loc"][1:]) or "body"
    return JSONResponse({"detail": f"{field}: {e['msg']}"}, status_code=422)


class Application(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    name: str = Field(min_length=1, max_length=80)
    dob: str = Field(max_length=10)
    ssn_last4: str = Field(pattern=r"^\d{4}$")
    address: str = Field(min_length=1, max_length=120)
    employer: str = Field(min_length=1, max_length=80)
    monthly_income: float = Field(gt=0, le=1_000_000)
    monthly_housing: float = Field(ge=0, le=100_000)
    price: float = Field(gt=0, le=1_000_000)
    down: float = Field(ge=0, le=1_000_000)
    fees: float = Field(ge=0, le=100_000)
    book_value: float = Field(gt=0, le=1_000_000)
    term_months: int = Field(ge=12, le=96)
    apr: float = Field(ge=0, le=36)

    @field_validator("dob")
    @classmethod
    def real_date(cls, v: str) -> str:
        date.fromisoformat(v)
        return v


class Docs(BaseModel):
    paystub: str = Field("", max_length=2000)
    license: str = Field("", max_length=1000)
    utility: str = Field("", max_length=1000)
    bureau: str = Field("", max_length=2000)


class CheckReq(BaseModel):
    case: str = Field("", max_length=20)
    app: Application
    docs: Docs
    reader: str = Field("rules", pattern="^(rules|model|made-up)$")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "deals": len(CASES), "gateway": llm.configured()}


@app.get("/api/deals")
def deals() -> dict:
    return {"as_of": AS_OF, "deals": CASES, "lenders": guides.LENDERS}


@app.post("/api/check")
def run_check(req: CheckReq, request: Request) -> dict:
    docs = req.docs.model_dump()
    result = check.check(req.app.model_dump(), docs, AS_OF)
    result["model"] = None
    if req.reader == "model":
        fwd = request.headers.get("x-forwarded-for", "")
        visitor = fwd.split(",")[0].strip() or (request.client.host if request.client else "")
        info, notes = model.second_read(docs, visitor)
        result["model"] = {**info, "notes": notes}
        model.apply(result, notes)
    elif req.reader == "made-up":
        notes = model.judge(docs, model.MADE_UP)
        result["model"] = {"used": False, "label": "A fixed reply written to be wrong. No model was called.",
                           "notes": notes}
        model.apply(result, notes)
    result["id"] = store.add(req.case if req.case in BY_ID else "edited", result["outcome"], result["findings"])
    return result


@app.get("/api/guides")
def ask(q: str = "", lender: str = "") -> dict:
    if not q.strip() or len(q) > 200:
        raise HTTPException(422, "q: write a question of 1 to 200 characters")
    if lender and lender not in guides.LENDERS:
        raise HTTPException(422, "lender: A, B or C")
    hits = guides.search(q, 3, lender)
    return {"passages": hits, "note": "" if hits else "No passage covers that."}


@app.get("/api/log")
def log() -> dict:
    return store.summary()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
