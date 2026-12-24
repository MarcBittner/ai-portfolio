"""HTTP API. Nothing a visitor sends is kept: the line, the readings and an own log live in the browser."""
import dataclasses
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import model, ownlog, words
from .line import LIMIT, Line, Money, effects, money, reasons, repair, split, trim, verdict
from .reader import CATALOGUE
from .replay import CONTROLS, IDS, NAMES, PERIODS, START, data, read, replay_order, rows

MAX_BODY = 1_000_000
SHOWN = 300
app = FastAPI(title="Order agent sign-off desk", docs_url="/docs", redoc_url=None)


@app.middleware("http")
async def size_limit(request: Request, call_next):
    length = request.headers.get("content-length")
    if request.method == "POST" and (length is None or not length.isdigit() or int(length) > MAX_BODY):
        return JSONResponse({"error": "That is too large. At most 1 MB fits."}, 413)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = ".".join(str(x) for x in first["loc"] if x != "body")
    return JSONResponse({"error": f"{where or 'Request'}: {first['msg']}"}, 422)


@app.exception_handler(HTTPException)
async def refused(_: Request, e: HTTPException):
    return JSONResponse({"error": e.detail}, e.status_code)


class LineIn(BaseModel):
    on: list[str] = Field(max_length=40)
    limit: float | None = Field(None, ge=0, le=1e12, allow_inf_nan=False)


class MoneyIn(BaseModel):
    orders: float = Field(2400, ge=1, le=10_000_000, allow_inf_nan=False)
    rate: float = Field(58, ge=0, le=10_000, allow_inf_nan=False)
    running: float = Field(4500, ge=0, le=1e9, allow_inf_nan=False)
    build: float = Field(30000, ge=0, le=1e9, allow_inf_nan=False)
    confirm: float = Field(3, ge=0, le=1000, allow_inf_nan=False)
    audit: float = Field(5, ge=0, le=100, allow_inf_nan=False)
    repair: float = Field(90, ge=0, le=100_000, allow_inf_nan=False)
    accept: float = Field(2, ge=0.1, le=50, allow_inf_nan=False)


class ReplayIn(BaseModel):
    line: LineIn | None = None  # none: the line to start with
    period: str | None = Field(None, max_length=40)
    proof: list[str] = Field([], max_length=60)
    opened: list[str] = Field([], max_length=60)
    money: MoneyIn = MoneyIn()
    readings: dict[str, dict] = Field({}, max_length=400)
    log: str | None = Field(None, max_length=600_000)


class CheckIn(BaseModel):
    text: str | None = Field(None, max_length=8000)
    order_id: str | None = Field(None, max_length=20)
    line: LineIn
    reading: dict | None = None
    use_model: bool = False


@app.get("/health")
def health():
    return {"status": "ok", "orders": len(data()[0]), "model": model.connected()}


@app.post("/api/replay")
def replay(q: ReplayIn):
    if q.log is None:
        found, ids, names, controls, first = rows(q.readings), IDS, NAMES, CONTROLS, START
        labels, thing, verb = PERIODS, "order", "book"
    else:
        try:
            found, ids = ownlog.parse(q.log)
        except ownlog.BadLog as e:
            raise HTTPException(422, str(e)) from e
        names, controls = {i: i for i in ids} | {LIMIT: "The case is not above the limit"}, set()
        first = Line(frozenset(ids))
        labels, thing, verb = {p: p for p in sorted({r.period for r in found})}, "case", "finish"
    periods = list(labels)
    period = q.period or periods[0]
    if period not in labels:
        raise HTTPException(422, f"There is no month {period}")
    line = first if q.line is None else Line(frozenset(q.line.on) & frozenset(ids) | controls, q.line.limit)
    proof = [p for p in periods[1:] if p in q.proof]
    basis = proof if period in proof else [period]
    shown = [r for r in found if r.period in basis]
    unseen = next((p for p in periods[1:] if p not in q.opened and p != period), None)
    terms = Money(**q.money.model_dump())
    alone, stopped = split(shown, line)
    v = verdict(shown, line, terms, proof=period in proof, tuned=period == periods[0], last=unseen is None)
    wrong = [r for r in alone if r.wrong]
    setting = [r for r in found if r.period == periods[0]]
    trimmed = trim(setting, line, ids, controls)
    fix = repair(shown, line, ids)
    say = {
        "where": " and ".join(labels[p] for p in basis), "next": labels.get(unseen), "wrong_value": sum(r.value for r in wrong),
        "money": money(shown, line, terms), "terms": terms, "thing": thing, "verb": verb, "cases": len(shown),
        "largest": max((r.value for r in alone), default=0), "limit": line.limit, "active": [names[i] for i in ids if i in line.on],
    }
    say |= words.headline(v, say)
    if q.log is not None:
        say["title"], say["text"] = (say[k].replace("orders", "cases").replace("order ", "case ").replace("books", "finishes")
                                     .replace("booked", "finished").replace("booking", "result") for k in ("title", "text"))
    order = sorted(shown, key=lambda r: (not (r.wrong and not reasons(r, line)), r.period, r.id))
    listed = order if len(order) <= SHOWN else order[:SHOWN]
    return {
        "line": {"on": [i for i in ids if i in line.on], "limit": line.limit},
        "periods": [{"id": p, "label": labels[p], "cases": sum(r.period == p for r in found), "opened": p in q.opened or p == period,
                     "proof": p in proof} for p in periods],
        "period": period, "where": say["where"], "next": {"id": unseen, "label": labels[unseen]} if unseen else None,
        "checks": [e | {"name": names[e["id"]], "control": e["id"] in controls} for e in effects(shown, line, ids)],
        "counts": {"cases": len(shown), "alone": len(alone), "stopped": len(stopped), "wrong": len(wrong),
                   "wrong_value": say["wrong_value"], "stopped_wrong": sum(r.wrong for r in stopped), "largest": say["largest"]},
        "verdict": v | {"title": say["title"], "text": say["text"]}, "money": say["money"], "terms": dataclasses.asdict(terms),
        "repair": fix and fix | {"name": names[fix["id"]]},
        "trimmed": None if trimmed == line else {"on": [i for i in ids if i in trimmed.on], "limit": trimmed.limit,
                                                 "dropped": [names[i] for i in [*ids, LIMIT] if (
                                                     i in line.on - trimmed.on or i == LIMIT and line.limit != trimmed.limit)]},
        "cases": [{"id": r.id, "period": labels[r.period], "customer": r.customer, "value": r.value, "minutes": r.minutes, "wrong": r.wrong,
                   "stopped_by": [names[i] for i in reasons(r, line)], "note": r.note,
                   "unread": "read" in r.stops and q.log is None, "by_model": r.id in q.readings} for r in listed],
        "hidden": len(order) - len(listed), "own": q.log is not None, "model": model.connected(),
        "memo": words.memo(v, say),
    }


@app.post("/api/check")
def check(q: CheckIn):
    """One order: read it, look it up, check it, and say who books it. The same code as the replay."""
    order = data()[0].get(q.order_id or "")
    if q.order_id and not order:
        raise HTTPException(404, f"There is no order {q.order_id}")
    text = q.text if q.text is not None else (order or {}).get("text", "")
    if not text.strip():
        raise HTTPException(422, "Paste an order first.")
    if order and all(read(text)[1][f] != read(order["text"])[1][f] for f in ("po_number", "quote")):
        order = None  # another order was pasted over this one, so it has no past of its own
    same = bool(order) and text.strip() == order["text"].strip()
    reading, source, sent, trouble = q.reading, "earlier model reading" if q.reading else "rules", None, None
    if q.use_model:
        sent = model.outgoing(text)
        try:
            reading, source = model.ask(sent)
        except model.NoModel as e:
            reading, source, trouble = None, "rules", str(e)
    case = (order or {"id": "", "received": "9999", "desk": None}) | {"text": text}
    r = replay_order(case, reading)
    line = Line(frozenset(q.line.on) | CONTROLS, q.line.limit)
    value = value_of(r, order if same else None)
    stops = [i for i in IDS if i in r["fails"] and i in line.on]
    if line.limit is not None and value > line.limit:
        stops.append(LIMIT)
        r["fails"][LIMIT] = f"Worth {words.usd(value)}, the limit is {words.usd(line.limit)}"
    confirmed = None
    if reading:
        by_model, _, _ = read(text, reading)
        confirmed = {k: x for k, x in by_model.items() if x}
    return {
        "text": text, "order_id": q.order_id, "source": source, "trouble": trouble, "sent": sent, "refused": r["refused"],
        "reading": confirmed, "kept": r["kept"], "values": r["values"], "quote": r["quote"], "account": r["account"], "booking": r["booking"],
        "blocked": r["blocked"], "person": bool(stops or r["blocked"]),
        "fails": [{"id": i, "name": NAMES[i], "why": r["fails"][i], "active": i in stops} for i in [*IDS, LIMIT] if i in r["fails"]],
        "desk": {"booked": order["desk"], "minutes": order["minutes"], "note": order["note"], "wrong": r["wrong"]} if same else None,
        "items": CATALOGUE,
    }


def value_of(r: dict, order: dict | None) -> float:
    if order:
        return order["value"]
    amount = r["values"]["total"] or sum(x["qty"] * x["price"] for x in (r["booking"] or {"lines": []})["lines"])
    return amount * {"EUR": 1.1, "GBP": 1.3, "SEK": 0.1}.get(r["values"]["currency"] or "USD", 1)


@app.get("/api/sample-log")
def sample_log():
    return Response(ownlog.write(rows(), {i: NAMES[i] for i in IDS}, {"2026-Q3": "2026-07 to 09"}), media_type="text/csv; charset=utf-8", headers={
        "Cache-Control": "private, no-store", "Content-Disposition": 'attachment; filename="replay-log.csv"'})


@app.api_route("/api/{path:path}", methods=["GET", "POST"], include_in_schema=False)
def no_such_call(path: str):
    raise HTTPException(404, f"There is no /api/{path}")


WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web/dist"))
if WEB.is_dir():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def page(path: str):
        return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})
