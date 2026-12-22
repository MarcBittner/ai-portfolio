import json
import os
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from . import ai, db, rules

WEB = Path(os.environ.get("WEB_DIST", "web/out"))
PAGE = 25


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init()
    yield


app = FastAPI(title="Medical records request desk", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    with db.connect() as conn:
        conn.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/api/queue")
def queue(status: str = "Open", q: str = "", after: str = "") -> dict:
    """Keyset pagination: the cost of a page does not grow with how far in it is."""
    today = date.today()
    where, args = ["status = %s"], [status]
    if q:
        where.append("strpos(lower(patient), lower(%s)) > 0")
        args.append(q)
    if after:
        try:
            due, rid = after.split("_")
            args += [date.fromisoformat(due), int(rid)]
        except ValueError:
            raise HTTPException(422, "Bad page cursor") from None
        where.append("(due, id) > (%s, %s)")
    with db.connect() as conn:
        rows = conn.execute(
            f"SELECT id, patient, requester, requester_type, purpose, due, status FROM requests "
            f"WHERE {' AND '.join(where)} ORDER BY due, id LIMIT {PAGE + 1}", args).fetchall()
        counts = conn.execute(
            "SELECT count(*) FILTER (WHERE status = 'Open') AS open,"
            " count(*) FILTER (WHERE status = 'Open' AND due < %s) AS overdue,"
            " count(*) FILTER (WHERE status = 'Open' AND due BETWEEN %s AND %s) AS soon,"
            " count(*) FILTER (WHERE status = 'Released') AS released FROM requests",
            (today, today, today + timedelta(days=7))).fetchone()
    more = len(rows) > PAGE
    rows = rows[:PAGE]
    return {"rows": [{**r, "clock": rules.clock(r, today)} for r in rows], "counts": counts,
            "next": f"{rows[-1]['due']}_{rows[-1]['id']}" if more else None}


def load(conn, rid: int, lock: bool = False) -> dict:
    row = conn.execute("SELECT * FROM requests WHERE id = %s" + (" FOR UPDATE" if lock else ""), (rid,)).fetchone()
    if not row:
        raise HTTPException(404, "No such request")
    return row


def candidates(conn, req: dict) -> list[dict]:
    words = sorted(rules.tokens(req["patient"]), key=len, reverse=True)
    rows = conn.execute("SELECT * FROM charts WHERE dob = %s OR strpos(lower(name), %s) > 0 ORDER BY id",
                        (req["dob"], words[0] if words else "")).fetchall()
    out = []
    for c in rows:
        score, why = rules.match_score(req, c)
        out.append({**c, "score": score, "why": why})
    return sorted(out, key=lambda c: -c["score"])


def view(conn, rid: int) -> dict:
    req = load(conn, rid)
    today = date.today()
    docs = []
    if req["chart_id"]:
        docs = conn.execute(
            "SELECT d.* FROM documents d JOIN charts c ON c.person = d.person WHERE c.id = %s "
            "ORDER BY d.service_date DESC, d.id", (req["chart_id"],)).fetchall()
    for d in docs:
        d["withheld"] = rules.withheld(req, d)
    included = sum(1 for d in docs if not d["withheld"])
    return {**req, "clock": rules.clock(req, today), "checks": rules.checks(req, today),
            "candidates": candidates(conn, req), "documents": docs, "included": included,
            "blockers": [] if req["status"] == "Released" else rules.blockers(req, today, included),
            "audit": conn.execute("SELECT at, event FROM audit WHERE request_id = %s ORDER BY id", (rid,)).fetchall()}


@app.get("/api/requests/{rid}")
def detail(rid: int) -> dict:
    with db.connect() as conn:
        return view(conn, rid)


class Intake(BaseModel):
    patient: str = Field(min_length=3, max_length=80)
    dob: date
    requester: str = Field(min_length=2, max_length=80)
    requester_type: str = Field(pattern="^(patient|law firm|health plan|provider)$")
    letter: str = Field(min_length=20, max_length=2000)


@app.post("/api/requests", status_code=201)
def intake(body: Intake, idempotency_key: str = Header(min_length=8, max_length=80)) -> dict:
    """A sender that retries with the same key gets the same request back, never a second one."""
    today = date.today()
    found = ai.by_rules(body.letter)
    with db.connect() as conn:
        row = conn.execute(
            "INSERT INTO requests (intake_key, patient, dob, requester, requester_type, purpose, letter, received,"
            " due, status, scope_types, scope_from, scope_to) VALUES (%s,%s,%s,%s,%s,'New intake',%s,%s,%s,'Open',"
            "%s,%s,%s) ON CONFLICT (intake_key) DO NOTHING RETURNING id",
            (idempotency_key, body.patient, body.dob, body.requester, body.requester_type, body.letter, today,
             today + timedelta(days=30), found["record_types"], ai.valid_day(found["from"]) or date(1900, 1, 1),
             ai.valid_day(found["to"]) or today)).fetchone()
        if row:
            db.event(conn, row["id"], f"Request received from {body.requester}")
            return {"id": row["id"], "created": True}
        old = conn.execute("SELECT id FROM requests WHERE intake_key = %s", (idempotency_key,)).fetchone()
        return {"id": old["id"], "created": False}


@app.post("/api/requests/{rid}/read")
def read(rid: int, request: Request) -> dict:
    with db.connect() as conn:
        req = load(conn, rid)
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    found = ai.read_letter(req["letter"], visitor)
    with db.connect() as conn:
        db.event(conn, rid, f"Letter read by {found['source']}; scope not changed")
    on_file = {"record_types": req["scope_types"], "from": req["scope_from"], "to": req["scope_to"]}
    differs = sorted(set(found["record_types"]) ^ set(on_file["record_types"]))
    return {**found, "differs": differs}


def open_request(conn, rid: int) -> dict:
    req = load(conn, rid, lock=True)
    if req["status"] == "Released":
        raise HTTPException(409, "Already released")
    return req


class Signed(BaseModel):
    names: list[str] = []


@app.post("/api/requests/{rid}/authorization")
def new_authorization(rid: int, body: Signed) -> dict:
    if set(body.names) - set(rules.CATEGORIES):
        raise HTTPException(422, "Unknown category")
    today = date.today()
    with db.connect() as conn:
        req = open_request(conn, rid)
        auth = {"signed": str(today), "names": body.names}
        if req["requester_type"] != rules.PATIENT:
            auth.update(expires=str(today + timedelta(days=365)), recipient=req["requester"])
        conn.execute("UPDATE requests SET auth = %s WHERE id = %s", (Jsonb(auth), rid))
        named = ", ".join(rules.CATEGORIES[n] for n in body.names) or "no special category"
        db.event(conn, rid, f"New signed authorization logged, naming {named}")
        return view(conn, rid)


class Match(BaseModel):
    chart_id: int


@app.post("/api/requests/{rid}/match")
def match(rid: int, body: Match) -> dict:
    with db.connect() as conn:
        req = open_request(conn, rid)
        chart = next((c for c in candidates(conn, req) if c["id"] == body.chart_id), None)
        if not chart or chart["dob"] != req["dob"]:
            raise HTTPException(409, "Date of birth differs: this chart cannot be used")
        conn.execute("UPDATE requests SET chart_id = %s WHERE id = %s", (chart["id"], rid))
        db.event(conn, rid, f"Patient matched to {chart['source']} {chart['mrn']}")
        return view(conn, rid)


@app.post("/api/requests/{rid}/release")
def release(rid: int) -> dict:
    with db.connect() as conn:
        req = load(conn, rid, lock=True)
        if req["status"] == "Released":
            return view(conn, rid)
        now = view(conn, rid)
        if now["blockers"]:
            raise HTTPException(409, "; ".join(now["blockers"]))
        docs = now["documents"]
        package = {
            "included": [{"title": d["title"], "source": d["source"], "date": str(d["service_date"]),
                          "pages": d["pages"]} for d in docs if not d["withheld"]],
            "withheld": [{"title": d["title"], "reason": d["withheld"]} for d in docs if d["withheld"]],
        }
        package["pages"] = sum(d["pages"] for d in package["included"])
        conn.execute("UPDATE requests SET status = 'Released', released_at = now(), package = %s WHERE id = %s",
                     (Jsonb(json.loads(json.dumps(package))), rid))
        db.event(conn, rid, f"Released {len(package['included'])} records ({package['pages']} pages) to "
                            f"{req['requester']}")
        return view(conn, rid)


@app.post("/api/reset")
def reset() -> dict:
    db.reset()
    return {"status": "reset"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
