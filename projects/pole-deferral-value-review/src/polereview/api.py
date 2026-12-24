import csv
import io
import os
import re
import secrets
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import intake, ranges, rules, workbook
from .workspace import JOINING, Refused, Workspace, own_agreement

ROOT = Path(__file__).parents[2]
DATA = Path(os.environ.get("DATA_DIR", ROOT / "data"))
WEB = Path(os.environ.get("WEB_DIST", ROOT / "web" / "dist"))
MAX_BODY = 26 * 1024 * 1024
BIG_BODY = 1024 * 1024
MAX_SESSIONS = 2
MAX_COPIES = 8
COPY = "copy-"
IDLE_SECONDS = 60 * 60

app = FastAPI(title="Pole deferral value review")
app.add_middleware(GZipMiddleware, minimum_size=2000)


class Store:
    """The sample that nobody changes, and the private reviews: a visitor's copy of it, or their own files."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.sample = Workspace.sample(DATA)
        self.own: dict[str, Workspace] = {}

    def get(self, token: str | None) -> Workspace:
        if not token:
            return self.sample
        with self.lock:
            gone = [self.own.pop(t) for t, w in list(self.own.items()) if time.monotonic() - w.touched > IDLE_SECONDS]
            w = self.own.get(token)
            if w:
                w.touched = time.monotonic()
        for old in gone:
            old.close()
        if not w:
            raise expired(token)
        return w

    def add(self, w: Workspace, old: str | None = None) -> str:
        """Copies of the sample and own files have a limit each, so one kind never pushes out the other."""
        token = (COPY if w.is_sample else "") + secrets.token_urlsafe(24)
        most = MAX_COPIES if w.is_sample else MAX_SESSIONS
        with self.lock:
            gone = [self.own.pop(old, None)] if old else []
            same = sorted((t for t in self.own if t.startswith(COPY) == w.is_sample), key=lambda t: self.own[t].touched)
            gone += [self.own.pop(t) for t in same[:max(0, len(same) - most + 1)]]
            self.own[token] = w
        for left in filter(None, gone):
            left.close()
        return token

    def forget(self, token: str | None) -> None:
        with self.lock:
            w = self.own.pop(token, None) if token else None
        if w:
            w.close()


def expired(token: str) -> HTTPException:
    what, after = ("Your changes", "This is the sample as it started.") if token.startswith(COPY) else \
        ("Your files", "Load them again.")
    return HTTPException(404, {"kind": "expired", "message": f"{what} are no longer in memory. They are kept for one hour "
                               f"without use, or less when many people are here, and never stored. {after}"})


store = Store()
importing = threading.Lock()
# A workbook needs far more memory while it is written than the review it comes from.
writing = threading.Lock()
big_bodies = threading.BoundedSemaphore(1)
Token = Annotated[str | None, Header(alias="X-Review")]


@contextmanager
def review(token: str | None) -> Iterator[Workspace]:
    w = store.get(token)
    with w.lock:
        if w.closed:
            raise expired(token or "")
        yield w


@contextmanager
def change(token: str | None, response: Response) -> Iterator[Workspace]:
    """The review to change. The first change of a visitor makes their copy of the sample, and the answer names it."""
    if token:
        with review(token) as w:
            yield w
        return
    with review(None) as sample:
        w = sample.copy()
    try:
        yield w
    except Exception:
        w.close()
        raise
    response.headers["X-Review"] = store.add(w)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method in ("POST", "PUT"):
        size = request.headers.get("content-length")
        if size is None and "transfer-encoding" in request.headers:
            return JSONResponse({"detail": {"kind": "length", "message": "Send the size of the request."}}, 411)
        if int(size or 0) > MAX_BODY:
            return JSONResponse({"detail": {
                "kind": "too_large", "message": f"The files are {int(size) / 1048576:.0f} MB together. The limit is "
                f"{intake.MAX_FILE_BYTES // 1048576} MB for one file. Nothing was loaded."}}, 413)
        if int(size or 0) > BIG_BODY:
            if not big_bodies.acquire(blocking=False):
                return JSONResponse({"detail": {"kind": "busy", "message": "Other files are being read. Try again in "
                                                "a few seconds."}}, 429)
            try:
                return await call_next(request)
            finally:
                big_bodies.release()
    return await call_next(request)


@app.middleware("http")
async def never_stored(request: Request, call_next):
    """A public cache in front of the app would give one visitor's answer to the next."""
    answer = await call_next(request)
    if request.url.path.startswith("/api/"):
        answer.headers["Cache-Control"] = "private, no-store"
    return answer


@app.exception_handler(Refused)
def refused(_: Request, error: Refused) -> JSONResponse:
    return JSONResponse({"detail": {"kind": "refused", "message": str(error)}}, 409)


@app.exception_handler(intake.ImportStopped)
def stopped(_: Request, error: intake.ImportStopped) -> JSONResponse:
    return JSONResponse({"detail": error.detail}, 413 if error.detail["kind"] == "too_large" else 422)


@app.get("/health")
def health() -> dict:
    with review(None) as w:
        w.db.execute("SELECT 1").fetchone()
    return {"status": "ok"}


@app.get("/api/summary")
def summary(token: Token = None) -> dict:
    with review(token) as w:
        return w.summary()


@app.post("/api/run/{stage}")
def run(stage: Literal["read", "match", "check"], token: Token = None) -> dict:
    with review(token) as w:
        return {"read": w.read_counts, "match": w.run_match, "check": w.run_check}[stage]()


@app.get("/api/lists/{name}")
def ledger_list(name: str, token: Token = None) -> list[dict]:
    with review(token) as w:
        try:
            return w.ledger_rows(name)
        except KeyError:
            raise HTTPException(404, {"kind": "missing", "message": "No such list."}) from None


@app.get("/api/unmatched")
def unmatched(token: Token = None) -> dict:
    with review(token) as w:
        return w.unmatched()


@app.get("/api/open-groups")
def open_groups(token: Token = None) -> list[dict]:
    with review(token) as w:
        return w.open_groups()


@app.get("/api/circuits")
def circuits(token: Token = None) -> list[dict]:
    with review(token) as w:
        return w.circuits()


@app.get("/api/quarters")
def quarters(token: Token = None) -> list[dict]:
    with review(token) as w:
        return w.quarters()


@app.get("/api/not-counted")
def not_counted() -> list[str]:
    return workbook.NOT_COUNTED


def _known(w: Workspace, pole_id: str) -> None:
    if pole_id not in w.poles:
        raise HTTPException(404, {"kind": "missing", "message": f"There is no pole {pole_id[:40]} in the pole list."})


@app.get("/api/poles/{pole_id}")
def pole(pole_id: str, token: Token = None) -> dict:
    with review(token) as w:
        _known(w, pole_id)
        return w.pole(pole_id)


class Measurement(BaseModel):
    input: Literal["circ", "shell", "span", "angle", "tension", "cable"]
    value: float = Field(allow_inf_nan=False)


@app.post("/api/poles/{pole_id}/measurements")
def record(pole_id: str, body: Measurement, response: Response, token: Token = None) -> dict:
    with change(token, response) as w:
        _known(w, pole_id)
        return w.record(pole_id, body.input, body.value)


class HandMatch(BaseModel):
    order_id: str = Field(max_length=120)
    pole_id: str = Field(min_length=1, max_length=120)


@app.post("/api/matches")
def match_by_hand(body: HandMatch, response: Response, token: Token = None) -> dict:
    with change(token, response) as w:
        try:
            return w.match_by_hand(body.order_id, body.pole_id)
        except KeyError:
            raise HTTPException(404, {"kind": "missing", "message": "No such work order."}) from None


class Stop(BaseModel):
    district: str = Field(max_length=120)
    planner: str | None = Field(default=None, max_length=120)


@app.post("/api/orders/stop")
def stop(body: Stop, response: Response, token: Token = None) -> dict:
    with change(token, response) as w:
        return w.stop_orders(body.district, body.planner)


class File(BaseModel):
    name: str = Field(max_length=200)
    text: str
    columns: dict[str, str] | None = None


@app.post("/api/orders/late")
def late(response: Response, body: File | None = None, token: Token = None) -> dict:
    with change(token, response) as w:
        if body:
            if w.is_sample:
                raise Refused("The sample has its own late export. Load your own three files first.")
            return w.load_late(body.text, body.name, body.columns)
        if not w.is_sample:
            raise Refused("Choose the later export from your work order system.")
        return w.load_late(w.late_text())


Percent = Annotated[float, Field(ge=0, le=90)]


class Assumptions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    discount_rate: float = Field(default=0, ge=0, le=0.5)
    cost_growth: float = Field(default=0, ge=0, le=0.5)
    deferral_years: float = Field(default=0, ge=0, le=60)
    reinforce_cost: float = Field(default=0, ge=0, le=1_000_000)
    reinforce_years: float = Field(default=0, ge=0, le=60)
    target_poles: int | None = Field(default=None, ge=0, le=1_000_000)
    target_date: date | None = None
    closed_through: date | None = None
    results_days: int = Field(default=0, ge=0, le=1000)
    position_m: float = Field(default=0, ge=0, le=100)
    margin_m: float = Field(default=0, ge=0, le=100)
    id_check_m: float = Field(default=0, ge=0, le=1000)
    circ_loss_pct_year: float = Field(default=0, ge=0, le=3)
    circ_over_pct: float = Field(default=0, ge=0, le=20)
    shell_assumed_min_in: float = Field(default=1, ge=0.1, le=10)
    shell_drawing_pct: Percent = 0
    span_drawing_pct: Percent = 0
    span_assumed_pct: Percent = 0
    angle_drawing_deg: float = Field(default=0, ge=0, le=20)
    angle_assumed_deg: float = Field(default=0, ge=0, le=20)
    tension_drawing_pct: Percent = 0
    tension_assumed_pct: Percent = 0
    cable_drawing_pct: Percent = 0
    cable_assumed_pct: Percent = 0


def _limits() -> dict[str, list[float]]:
    out = {}
    for name, field in Assumptions.model_fields.items():
        bounds = {type(m).__name__: m for m in field.metadata}
        if "Ge" in bounds:
            out[name] = [bounds["Ge"].ge, bounds["Le"].le]
    return out


LIMITS = _limits()


def _shown(w: Workspace) -> dict:
    return {"values": w.assumptions, "limits": LIMITS, "ranges": list(ranges.DEFAULTS), "joining": list(JOINING),
            "rules": {"links": rules.LINKS, "read_on": rules.READ_ON}}


@app.get("/api/assumptions")
def assumptions(token: Token = None) -> dict:
    with review(token) as w:
        return _shown(w)


@app.put("/api/assumptions")
def change_assumptions(body: Assumptions, response: Response, token: Token = None) -> dict:
    with change(token, response) as w:
        w.set_assumptions(body.model_dump(exclude_unset=True))
        return _shown(w)


def _download(content: bytes | str, name: str, kind: str) -> Response:
    return Response(content, media_type=kind, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/api/review")
def review_workbook(token: Token = None) -> Response:
    with writing, review(token) as w:
        return _download(workbook.build(w), "value-review.xlsx",
                         "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def _csv(rows: list[dict]) -> str:
    def safe(v: object) -> object:
        # A spreadsheet runs text that starts like a formula. Plain negative numbers are fine.
        risky = isinstance(v, str) and v[:1] in tuple("=+-@\t\r") and not re.fullmatch(r"-?\d+(\.\d+)?", v)
        return "'" + v if risky else v
    out = io.StringIO()
    if rows:
        writer = csv.DictWriter(out, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows({k: safe(v) for k, v in r.items()} for r in rows)
    return out.getvalue()


@app.get("/api/crew-cards")
def crew_cards(token: Token = None) -> Response:
    with review(token) as w:
        rows = [{"pole_id": r["pole_id"], "district": r["district"], "circuit": r["circuit"],
                 "latitude": w.poles[r["pole_id"]]["latitude"], "longitude": w.poles[r["pole_id"]]["longitude"],
                 "what_to_measure": r["visit"]["text"], "also_record": ", ".join(r["visit"]["also_record"]),
                 "planned_cost": r["cost"], "measured_value": "", "measured_on": ""}
                for r in w.ledger_rows("measure")]
    return _download(_csv(rows), "crew-cards.csv", "text/csv")


@app.get("/api/orders-to-stop")
def orders_to_stop(token: Token = None) -> Response:
    with review(token) as w:
        rows = [{k: r[k] for k in ("order_id", "pole_id", "district", "planner", "due_date", "cost", "result_date")}
                for r in w.ledger_rows("still_open")]
    return _download(_csv(rows), "orders-to-stop.csv", "text/csv")


Kind = Literal["poles", "plan", "orders"]


@app.get("/api/templates/{kind}")
def template(kind: Kind) -> Response:
    lines = (DATA / intake.FILE_NAMES[kind]).read_text().split("\n")
    return _download("\n".join(lines[:4]) + "\n", f"template-{intake.FILE_NAMES[kind]}", "text/csv")


@app.get("/api/samples/{kind}")
def sample_file(kind: Kind, problem: Literal["centimetres", "missing", "duplicates"] | None = None) -> Response:
    """The sample files, whole or with one mistake put in, to try the import with."""
    with (DATA / intake.FILE_NAMES[kind]).open() as f:
        rows = list(csv.DictReader(f))
    if kind == "poles" and problem == "centimetres":
        for r in rows[100:160]:
            if r["groundline_circumference_in"]:
                r["groundline_circumference_in"] = f"{float(r['groundline_circumference_in']) * intake.CM_PER_INCH:.1f}"
    elif kind == "poles" and problem == "missing":
        for r in rows:
            del r["span_ahead_ft"]
    elif kind == "poles" and problem == "duplicates":
        rows += [rows[4], rows[41]]
    return _download(_csv(rows), intake.FILE_NAMES[kind], "text/csv")


class Files(BaseModel):
    poles: File
    plan: File
    orders: File
    centimetres: bool = False


@app.post("/api/import/columns")
def columns(body: Files) -> dict:
    out = {}
    for kind in intake.FILES:
        f = getattr(body, kind)
        table = intake.read(kind, f.name, f.text)
        out[kind] = {"name": f.name, "rows": len(table.rows), "columns": table.columns, "first": table.rows[:2],
                     "suggested": intake.suggest(table),
                     "fields": [{"name": c.name, "need": c.need} for c in intake.FILES[kind]]}
    return out


@app.post("/api/import", status_code=201)
def load(body: Files, token: Token = None) -> dict:
    if not importing.acquire(timeout=20):
        raise HTTPException(429, {"kind": "busy", "message": "Other files are being read. Try again in a moment."})
    try:
        rows = {}
        for kind, reader in (("poles", lambda t, m: intake.poles(t, m, body.centimetres)), ("plan", intake.plan),
                             ("orders", intake.orders)):
            f = getattr(body, kind)
            table = intake.read(kind, f.name, f.text)
            rows[kind] = reader(table, f.columns or intake.suggest(table))
        w = Workspace(rows["poles"], rows["plan"], rows["orders"], own_agreement())
        if not w.planned:
            w.close()
            raise intake.ImportStopped("no_match", "No pole of the plan is in the pole list. Check that both files use "
                                       "the same pole numbers.", "plan")
        return {"review": store.add(w, token), "summary": w.summary()}
    finally:
        importing.release()


@app.delete("/api/import")
def forget(token: Token = None) -> dict:
    store.forget(token)
    return {"status": "forgotten"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
