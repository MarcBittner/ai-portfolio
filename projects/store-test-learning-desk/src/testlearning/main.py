"""HTTP face. Keeps nothing: the reader's ledger arrives with each request and is gone after the answer."""
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import brief, desk, gate, learn
from .ledger import LedgerError, dump, parse

app = FastAPI(title="Store test learning desk")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class RulesIn(Strict):
    split: bool = True
    case_studies: bool = True
    few_orders: bool = True
    sharing: bool = True

    def rules(self) -> learn.Rules:
        return learn.Rules(**self.model_dump())


class StoreIn(Strict):
    name: str = Field(max_length=80)
    monthly_visitors: int | None = Field(None, ge=1000, le=500_000_000)
    conversion: float | None = Field(None, ge=0.001, le=0.5)
    order_value: float | None = Field(None, ge=1, le=100_000)
    margin: float | None = Field(None, ge=0.01, le=1)


class PlayIn(Strict):
    exposure: float | None = Field(None, ge=0.01, le=1)
    build_days: float | None = Field(None, ge=0, le=365)


class LedgerIn(Strict):
    csv: str = Field(max_length=100_000)
    rules: RulesIn = RulesIn()


class DeskIn(LedgerIn):
    store: StoreIn | None = None
    changes: dict[str, PlayIn] = Field(default_factory=dict, max_length=200)


class PlayRequest(DeskIn):
    play: str = Field(max_length=80)


class TextIn(PlayRequest):
    text: str = Field(max_length=4000)


class RecordIn(DeskIn):
    play: str = Field(max_length=80)
    planned_visitors: int = Field(ge=1, le=9_999_999_999)
    visitors_a: int = Field(ge=0, le=9_999_999_999)
    orders_a: int = Field(ge=0, le=9_999_999_999)
    visitors_b: int = Field(ge=0, le=9_999_999_999)
    orders_b: int = Field(ge=0, le=9_999_999_999)


@app.exception_handler(LedgerError)
def ledger_error(_: Request, e: LedgerError):
    more = len(e.problems) - 12
    return JSONResponse({"problems": e.problems[:12] + ([f"and {more} more"] if more > 0 else [])}, 422)


@app.exception_handler(RequestValidationError)
def field_error(_: Request, e: RequestValidationError):
    return JSONResponse({"problems": [
        f"{str(x['loc'][-1]).replace('_', ' ')}: {x['msg'][0].lower()}{x['msg'][1:]}" for x in e.errors()[:12]]}, 422)


@app.middleware("http")
async def headers(request: Request, call_next):
    r = await call_next(request)
    if not request.url.path.startswith("/assets/"):
        r.headers["Cache-Control"] = "no-store"
    return r


def _open(body: DeskIn):
    tests = parse(body.csv)
    known = desk.stores(tests)
    if body.store:
        store = next((s for s in known if s["name"] == body.store.name), None)
        if store is None:
            raise LedgerError([f"{body.store.name} is not in the ledger"])
        store = store | {k: v for k, v in body.store.model_dump(exclude={"name"}).items() if v is not None}
    else:
        store = next((s for s in known if s["name"] == "Home 1"), known[0])
    changes = {p: c.model_dump(exclude_none=True) for p, c in body.changes.items()}
    return tests, known, store, desk.recommend(tests, store, body.rules.rules(), changes)


def _one(rows: list[dict], play: str) -> dict:
    row = next((r for r in rows if r["play"] == play), None)
    if row is None:
        raise LedgerError([f"No test of \"{play}\" in the ledger"])
    return row


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sample")
def sample():
    return {"csv": desk.sample_csv()}


@app.post("/api/desk")
def show(body: DeskIn):
    tests, known, store, rows = _open(body)
    return {"stores": known, "store": store, "rows": rows, "library_pick": desk.library_pick(rows),
            "tests": [desk.evidence_row(t, learn.judge(t, store["name"], body.rules.rules())) | {"play": t.play}
                      for t in tests],
            "model": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.post("/api/record")
def record(body: RecordIn):
    tests, _, store, rows = _open(body)
    _one(rows, body.play)
    new = desk.result_row(tests, store, body.play, body.planned_visitors,
                          (body.visitors_a, body.orders_a, body.visitors_b, body.orders_b))
    return {"csv": dump([*tests, new]), "learned": desk.learned(tests, new, body.rules.rules())}


@app.post("/api/replay")
def replay(body: LedgerIn):
    return gate.decide(gate.replay(parse(body.csv), body.rules.rules()))


@app.post("/api/brief")
def write_brief(body: PlayRequest):
    _, known, store, rows = _open(body)
    return brief.write(_one(rows, body.play), store, [s["name"] for s in known])


@app.post("/api/check")
def check_brief(body: TextIn):
    _, known, store, rows = _open(body)
    return {"checks": brief.check(body.text, _one(rows, body.play), store, [s["name"] for s in known])}


_dist = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web/dist"))
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True))
