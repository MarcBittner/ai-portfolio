"""The REST API. Every address under a matter looks its ids up in the signed-in firm's own file: an id from
the other firm is simply not there, and the answer is 404."""

import json
import os
import tempfile
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import readings, score
from .matter import SAMPLE, long_day, sample_work, served_by_us_due
from .store import OWN_PAPERS, Visitors, new_id

STATIC = Path(__file__).parent / "static"
LABELS = {"email": "The email", "statements": "Attachment 1: fourteen statements",
          "order": "Attachment 2: the court's order", "trial_moved": "A new order from the court",
          "extension": "A second email", "june_may_slip": "A third email"}
FIRM_B_LABELS = {"statements": "The fourteen statements you served", "order": "The court's order"}


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NewPaper(Body):
    next: Literal["trial_moved", "extension", "june_may_slip"]


class Approval(Body):
    line_id: str = Field(max_length=40)
    fingerprint: str = Field(max_length=40)
    day: str | None = Field(default=None, max_length=10)


class Approvals(Body):
    approvals: list[Approval] = Field(min_length=1, max_length=5)


class Session(BaseModel):
    firm: Literal["A", "B"]
    matter_id: str


class PaperRef(BaseModel):
    id: str
    key: str
    label: str


class Line(BaseModel):
    id: str
    event: str
    what: str
    status: Literal["settled", "lawyer", "waiting"]
    day: str | None
    days: list[str]
    reason: str | None
    cost: str | None
    sentence: dict | None
    how: list[list[str]]
    rule: dict
    stopped: dict | None
    fingerprint: str
    approved: str | None = None
    approval_id: str | None = None
    moved_from: str | None = None
    approval_lost: bool = False


class Matter(BaseModel):
    matter_id: str
    entry_id: str
    firm: Literal["A", "B"]
    found: bool
    now: str
    case: str
    email: dict | None
    papers: list[PaperRef]
    next: list[dict]
    lines: list[Line]
    change: str | None
    notes: list[dict]
    recorded_on: str
    history: list[dict]


class Paper(BaseModel):
    id: str
    title: str
    text: str


class Problem(BaseModel):
    detail: str


class Moved(Problem):
    line: Line


ERRORS = {404: {"model": Problem}, 409: {"model": Problem}}

app = FastAPI(title="Served papers, due dates", docs_url=None, redoc_url=None)
visitors = Visitors(Path(os.environ.get("DATA_DIR") or Path(tempfile.gettempdir()) / "served-papers"))
TOTALS = score.score()


@app.middleware("http")
async def guard(request: Request, call_next):
    # A body sent in pieces states no length, so it is refused rather than read.
    if "transfer-encoding" in request.headers or int(request.headers.get("content-length") or 0) > 4096:
        return JSONResponse({"detail": "That request is too large."}, status_code=413)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def signed_in(sid: str | None = Cookie(default=None)) -> str:
    if visitors.firm(sid) is None:
        raise HTTPException(404, "This visit has ended. Reload the page to start again.")
    return sid


def visit(response: Response, sid: str | None) -> str:
    if visitors.firm(sid) is None:
        sid = visitors.start()
        response.set_cookie("sid", sid, httponly=True, samesite="lax")
    return sid


def session_of(sid: str) -> Session:
    with visitors.database(sid) as (firm, db):
        return Session(firm=firm, matter_id=db.execute("SELECT id FROM matter").fetchone()[0])


def check_matter(db, matter_id: str) -> bool:
    row = db.execute("SELECT found FROM matter WHERE id = ?", (matter_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "There is no such case here.")
    return bool(row[0])


def added_up_to(db, seq: int) -> list[str]:
    return [r[0] for r in db.execute("SELECT added FROM entry WHERE seq BETWEEN 1 AND ? ORDER BY seq", (seq,))]


def waiting_line() -> dict:
    """Firm B's whole list. It is counted from the paper Firm B served itself: no reading and nothing of Firm A's."""
    due, rule = served_by_us_due(next(p["text"] for p in SAMPLE["papers"] if p["id"] == "statements"))
    return {"event": "admissions_answer", "what": f"Waiting for Firm A's answers, {due:%B} {due.day}",
            "status": "waiting", "day": due.isoformat(), "days": [], "reason": None, "cost": None, "sentence": None,
            "how": [], "rule": rule, "stopped": None, "fingerprint": ""}


def show(db, firm: str, matter_id: str, entry_id: str | None = None) -> Matter:
    found = check_matter(db, matter_id)
    if entry_id is None:
        entry_id, seq = db.execute("SELECT id, seq FROM entry ORDER BY seq DESC LIMIT 1").fetchone()
    else:
        row = db.execute("SELECT seq FROM entry WHERE id = ?", (entry_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "There is no such state here.")
        seq = row[0]
    added = added_up_to(db, seq)
    ids = {key: pid for pid, key in db.execute("SELECT id, key FROM paper")}
    line_ids = {event: lid for lid, event in db.execute("SELECT id, event FROM line")}
    shown = [PaperRef(id=ids[k], key=k, label=(FIRM_B_LABELS if firm == "B" else LABELS)[k]) for k in (*OWN_PAPERS[firm], *added)]
    lines, change, notes = [], None, []
    if firm == "B":
        lines = [waiting_line()]
    elif found:
        work = sample_work(added)
        notes = [dict(n, paper_id=ids[n["paper"]]) for n in work["notes"]]
        before = {r["event"]: r for r in sample_work(added[:-1])["lines"]} if added else {}
        latest = {}
        for aid, event, fingerprint, day in db.execute("SELECT id, event, fingerprint, day FROM approval ORDER BY rowid"):
            latest[event] = (aid, fingerprint, day)
        for row in work["lines"]:
            aid, fingerprint, day = latest.get(row["event"], (None, None, None))
            current = fingerprint == row["fingerprint"]
            old = before.get(row["event"])
            moved = old is not None and (old["day"], old["days"]) != (row["day"], row["days"])
            sentence = dict(row["sentence"], paper_id=ids[row["sentence"]["paper"]])
            lines.append(dict(row, sentence=sentence, approved=day if current else None,
                              approval_id=aid if current else None,
                              moved_from=(old["day"] or old["days"][0]) if moved else None,
                              approval_lost=fingerprint is not None and not current))
        if added:
            change = change_text(lines, notes, added[-1])
    for row in lines:
        row["id"] = line_ids[row["event"]]
    return Matter(
        matter_id=matter_id, entry_id=entry_id, firm=firm, found=found or firm == "B", now=SAMPLE["now"],
        case=SAMPLE["case"], email=SAMPLE["email"] if firm == "A" else None, papers=shown,
        next=[{"key": k, "label": v["label"], "arrived": k in added}
              for k, v in SAMPLE["next"].items()] if firm == "A" else [],
        lines=lines, change=change, notes=notes, recorded_on=recorded_day(),
        history=[{"entry_id": eid, "label": SAMPLE["next"][key]["label"] if key else "The first three papers"}
                 for eid, key in db.execute("SELECT id, added FROM entry ORDER BY seq")])


def recorded_day() -> str:
    return long_day_plain(json.loads((readings.DATA / "readings" / "sample.json").read_text())["recorded_on"])


def long_day_plain(iso: str) -> str:
    return long_day(date.fromisoformat(iso)).split(", ", 1)[1]


def change_text(lines: list[dict], notes: list[dict], last: str) -> str:
    moved = sum(1 for r in lines if r["moved_from"])
    if not moved:
        why = next((n["why"] for n in notes if n["paper"] == last), "This paper changes no date.")
        return f"Nothing moved. {why}"
    stand = len(lines) - moved
    lost = sum(1 for r in lines if r["moved_from"] and r["approval_lost"])
    if lost:
        again = f" {lost} {'needs' if lost == 1 else 'need'} your approval again."
    elif any(r["moved_from"] and r["approved"] for r in lines):
        again = ""
    else:
        again = " No moved date had been approved yet."
    return f"{moved} {'date' if moved == 1 else 'dates'} moved, {stand} {'stands' if stand == 1 else 'stand'}.{again}"


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/session", response_model=Session)
def get_session(response: Response, sid: str | None = Cookie(default=None)):
    return session_of(visit(response, sid))


@app.post("/api/session/switch", response_model=Session)
def switch_session(response: Response, sid: str | None = Cookie(default=None)):
    """The demo's stand-in for signing in as the other firm. It takes no input."""
    sid = visit(response, sid)
    visitors.switch(sid)
    return session_of(sid)


@app.post("/api/reset", response_model=Session)
def reset(response: Response, sid: str | None = Cookie(default=None)):
    sid = visit(response, sid)
    visitors.reset(sid)
    return session_of(sid)


@app.get("/api/bundles")
def bundle_totals():
    return TOTALS


@app.get("/api/matters/{matter_id}", response_model=Matter, responses=ERRORS)
def get_matter(matter_id: str, sid: str = Depends(signed_in)):
    with visitors.database(sid) as (firm, db):
        return show(db, firm, matter_id)


@app.get("/api/matters/{matter_id}/entries/{entry_id}", response_model=Matter, responses=ERRORS)
def get_entry(matter_id: str, entry_id: str, sid: str = Depends(signed_in)):
    with visitors.database(sid) as (firm, db):
        return show(db, firm, matter_id, entry_id)


@app.get("/api/matters/{matter_id}/papers/{paper_id}", response_model=Paper, responses=ERRORS)
def get_paper(matter_id: str, paper_id: str, sid: str = Depends(signed_in)):
    with visitors.database(sid) as (firm, db):
        check_matter(db, matter_id)
        row = db.execute("SELECT key FROM paper WHERE id = ?", (paper_id,)).fetchone()
        arrived = (*OWN_PAPERS[firm], *added_up_to(db, 99))
        if row is None or row[0] not in arrived:
            raise HTTPException(404, "There is no such paper here.")
        key = row[0]
    book = {p["id"]: p for p in SAMPLE["papers"]} | {k: v["paper"] for k, v in SAMPLE["next"].items()}
    return Paper(id=paper_id, title=LABELS[key], text=book[key]["text"])


@app.post("/api/matters/{matter_id}/read", response_model=Matter, responses=ERRORS)
def find_dates(matter_id: str, sid: str = Depends(signed_in)):
    with visitors.database(sid) as (firm, db):
        check_matter(db, matter_id)
        db.execute("UPDATE matter SET found = 1")
        return show(db, firm, matter_id)


@app.post("/api/matters/{matter_id}/papers", response_model=Matter, responses=ERRORS)
def add_paper(matter_id: str, body: NewPaper, sid: str = Depends(signed_in)):
    with visitors.database(sid) as (firm, db):
        found = check_matter(db, matter_id)
        if firm != "A":
            raise HTTPException(404, "No such paper arrives on this side.")
        if not found:
            raise HTTPException(409, "Find the dates first.")
        if db.execute("SELECT 1 FROM entry WHERE added = ?", (body.next,)).fetchone():
            raise HTTPException(409, "That paper is already in the file.")
        db.execute("INSERT INTO entry (id, seq, added) SELECT ?, max(seq) + 1, ? FROM entry",
                   (new_id("state"), body.next))
        return show(db, firm, matter_id)


@app.post("/api/matters/{matter_id}/approvals", response_model=Matter,
          responses={**ERRORS, 409: {"model": Moved}, 422: {"model": Problem}})
def approve(matter_id: str, body: Approvals, sid: str = Depends(signed_in)):
    with visitors.database(sid) as (firm, db):
        found = check_matter(db, matter_id)
        events = {lid: event for lid, event in db.execute("SELECT id, event FROM line")}
        if firm != "A" or any(a.line_id not in events for a in body.approvals):
            raise HTTPException(404, "There is no such line here.")
        if not found:
            raise HTTPException(409, "Find the dates first.")
        current = {r.event: r for r in show(db, firm, matter_id).lines}
        rows = []
        for item in body.approvals:
            line = current.get(events[item.line_id])
            if line is None:
                raise HTTPException(404, "There is no such line here.")
            if item.fingerprint != line.fingerprint:
                now = long_day_plain(line.day or line.days[0]) if line.day or line.days else "no day"
                return JSONResponse(status_code=409, content={
                    "detail": f"This line changed after you opened it. It now says {now}. Nothing was approved.",
                    "line": line.model_dump()})
            choices = [line.day] if line.day else line.days
            day = item.day or line.day
            if day is None or day not in choices:
                raise HTTPException(422, "Choose one of the days offered for this line.")
            rows.append((new_id("ok"), line.event, line.fingerprint, day))
        db.executemany("INSERT INTO approval VALUES (?, ?, ?, ?)", rows)
        return show(db, firm, matter_id)


@app.get("/api/matters/{matter_id}/approvals/{approval_id}", responses=ERRORS)
def get_approval(matter_id: str, approval_id: str, sid: str = Depends(signed_in)):
    with visitors.database(sid) as (_, db):
        check_matter(db, matter_id)
        row = db.execute("SELECT event, fingerprint, day FROM approval WHERE id = ?", (approval_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "There is no such approval here.")
    return {"id": approval_id, "event": row[0], "fingerprint": row[1], "day": row[2]}


if STATIC.is_dir():
    app.mount("/", StaticFiles(directory=STATIC, html=True), name="page")
