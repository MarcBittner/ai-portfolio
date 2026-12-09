import hashlib
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from huntverify import __version__, agent, hunts, telemetry, verify

HERE = Path(__file__).parent
app = FastAPI(title="macos-hunt-verifier", version=__version__)
# Per-visitor state: one visitor's approval never enables another's alert.
_rules: dict[tuple[str, str], dict] = {}
_audit: dict[str, list[str]] = {}


class DraftIn(BaseModel):
    hunt: str
    previous: str = Field("", max_length=2000)
    failed: str = Field("", max_length=1000)


class QueryIn(BaseModel):
    hunt: str
    sql: str = Field(min_length=1, max_length=2000)


class ApproveIn(BaseModel):
    rule: str
    approver: str = Field(min_length=2, max_length=40)


class NoteIn(BaseModel):
    rule: str
    event_id: str


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


def _session(request: Request) -> str:
    return request.headers.get("x-session", "")[:40] or _visitor(request)


def _hunt(hid: str) -> str:
    if hid not in hunts.HUNTS:
        raise HTTPException(404, "no such hunt")
    return hid


def _log(sid: str, line: str) -> None:
    if len(_audit) > 500:
        _audit.clear()
        _rules.clear()
    _audit.setdefault(sid, []).append(line)
    del _audit[sid][:-50]


def _rule(sid: str, rid: str) -> dict:
    r = _rules.get((sid, rid))
    if not r:
        raise HTTPException(404, "no such rule: verify the query first")
    return r


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/hunts")
def list_hunts() -> dict:
    return {"hunts": [{"id": i, **h, "schema": telemetry.schema_text([h["table"]])} for i, h in hunts.HUNTS.items()],
            "bad": [{"name": n, "hunt": h, "sql": s} for n, h, s, _ in hunts.BAD]}


@app.post("/api/draft")
def draft(body: DraftIn, request: Request) -> dict:
    return agent.draft(_hunt(body.hunt), _visitor(request), body.failed, body.previous)


@app.post("/api/verify")
def check(body: QueryIn, request: Request) -> dict:
    result = verify.verify(_hunt(body.hunt), body.sql)
    sid = _session(request)
    rid = hashlib.sha256(f"{body.hunt}\n{body.sql}".encode()).hexdigest()[:10]
    _rules.setdefault((sid, rid), {"hunt": body.hunt, "sql": body.sql, "passed": result["passed"], "approver": ""})
    _log(sid, f"verify {rid} ({body.hunt}): {'passed' if result['passed'] else 'refused'}")
    return {"rule": rid, **result}


@app.post("/api/approve")
def approve(body: ApproveIn, request: Request) -> dict:
    sid = _session(request)
    r = _rule(sid, body.rule)
    if not r["passed"]:
        _log(sid, f"approve {body.rule}: refused, checks failed")
        raise HTTPException(409, "this query failed verification and cannot be approved")
    r["approver"] = body.approver
    _log(sid, f"approve {body.rule}: by {body.approver}")
    return {"rule": body.rule, "approver": body.approver}


@app.post("/api/alerts/{rid}")
def alerts(rid: str, request: Request) -> dict:
    sid = _session(request)
    r = _rule(sid, rid)
    if not r["approver"]:
        _log(sid, f"enable {rid}: refused, not approved")
        raise HTTPException(409, "not approved: a person has to approve this query before it alerts")
    rows, _ = verify.run(r["sql"], verify.TRAIN_SEED)
    full, _ = telemetry.database(verify.TRAIN_SEED)
    found: dict[str, dict] = {}
    for row in rows:
        host, ts = full.execute(f"SELECT host, ts FROM {hunts.HUNTS[r['hunt']]['table']} WHERE event_id = ?", (row["event_id"],)).fetchone()
        if host not in found or ts < found[host]["ts"]:
            found[host] = {"event_id": row["event_id"], "host": host, "ts": ts}
    _log(sid, f"enable {rid}: {len(found)} host alerts (simulated)")
    return {"alerts": sorted(found.values(), key=lambda a: a["ts"])}


@app.post("/api/note")
def alert_note(body: NoteIn, request: Request) -> dict:
    sid = _session(request)
    r = _rule(sid, body.rule)
    match = next((a for a in alerts(body.rule, request)["alerts"] if a["event_id"] == body.event_id), None)
    if not match:
        raise HTTPException(404, "no such alert")
    events = verify.timeline(match["host"], match["ts"])
    facts = {"host": match["host"], "ts": match["ts"], "title": hunts.HUNTS[r["hunt"]]["title"], "events": len(events), "sources": sorted({e["source"] for e in events})}
    return {"timeline": events, "note": agent.note(facts, _visitor(request))}


@app.get("/api/coverage")
def coverage(missing: str = "") -> dict:
    if missing and missing not in telemetry.SOURCES:
        raise HTTPException(404, "no such source")
    return {"sources": [{"id": t, "name": n} for t, (n, _) in telemetry.SOURCES.items()], "hunts": verify.coverage(missing)}


@app.get("/api/eval")
def run_eval() -> dict:
    return verify.evaluate()


@app.get("/api/audit")
def audit(request: Request) -> dict:
    return {"log": _audit.get(_session(request), [])}
