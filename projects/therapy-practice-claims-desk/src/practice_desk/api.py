from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import time
from pathlib import Path

import psycopg
from fastapi import FastAPI, Header, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from . import cpt, draft, llm, phi, seed, trace
from .clearinghouse import Clearinghouse, LostResponse, Rejected
from .pg import Cluster, Db

STATIC = Path(__file__).parent / "static"
SCHEMA = (Path(__file__).parent / "schema.sql").read_text()
AGING_SQL = ("SELECT id, ccn, payer_code, billed_cents, submitted_at FROM claims "
             "WHERE clinician_id = %s AND status = 'submitted' AND submitted_at < now() - interval '30 days' "
             "ORDER BY submitted_at LIMIT 50")
INDEX_SQL = "CREATE INDEX claims_aging ON claims (clinician_id, status, submitted_at)"
LOG_SKIP = ("/api/perf", "/api/traces", "/api/overview", "/api/reset")
STATE: dict = {"ready": False, "indexed": False, "db": None, "cluster": None}
CH = Clearinghouse()


def db() -> Db:
    return STATE["db"]


def boot() -> None:
    external = os.environ.get("DATABASE_URL")
    cluster = None if external else Cluster(Path(os.environ.get("PGROOT", "/tmp/practice-desk")))
    if cluster:
        cluster.start()
    d = Db(external or cluster.dsn())
    if external:
        d.exec("DROP SCHEMA public CASCADE")
        d.exec("CREATE SCHEMA public")
    d.exec(SCHEMA)
    seed.seed_small(d)
    seed.seed_bulk(d)
    CH.reset({r["code"] for r in d.rows("SELECT code FROM payers")})
    STATE.update(cluster=cluster, db=d, indexed=False, ready=True)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    boot()
    yield
    STATE["db"].close()
    if STATE["cluster"]:
        STATE["cluster"].stop()


app = FastAPI(title="Therapy practice claims desk", lifespan=lifespan)


@app.middleware("http")
async def request_log(request: Request, call_next):
    if not request.url.path.startswith("/api/"):
        return await call_next(request)
    t = trace.start(request.method, request.url.path)
    t0 = time.perf_counter()
    status, err = 500, None
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["x-trace-id"] = t.id
        return response
    except Exception as e:
        err = f"{type(e).__name__}: {e}"
        raise
    finally:
        ms = (time.perf_counter() - t0) * 1000
        if not request.url.path.startswith(LOG_SKIP) and STATE["ready"]:
            route = request.scope.get("route")
            if err is None and status >= 400:
                bad = next((s["error"] for s in t.spans if s.get("error")), None)
                err = bad or f"HTTP {status}"
            with contextlib.suppress(Exception):
                trace._current.set(None)
                db().exec("INSERT INTO request_log (trace_id, method, route, path, status, ms, index_state, spans, error) "
                          "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)", t.id, request.method, route.path if route else request.url.path,
                          request.url.path, status, ms, "indexed" if STATE["indexed"] else "no index", json.dumps(t.spans), err)


def fail(status: int, message: str, **extra) -> JSONResponse:
    return JSONResponse({"error": message, **extra}, status_code=status)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


@app.get("/health")
def health():
    return {"ok": STATE["ready"]}


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/overview")
def overview():
    d = db()
    stats = d.rows("SELECT status, count(*) n, coalesce(sum(billed_cents),0) billed, coalesce(sum(paid_cents),0) paid "
                   "FROM claims WHERE source <> 'legacy_import' GROUP BY 1")
    return {
        "clinicians": d.rows("SELECT id, name, credential FROM clinicians WHERE practice_id = 1 ORDER BY id"),
        "claims_by_status": stats,
        "claims_rows": d.one("SELECT count(*) n FROM claims")["n"],
        "postgres": d.one("SHOW server_version")["server_version"].split()[0],
        "indexed": STATE["indexed"],
        "model_gateway": llm.enabled(),
        "clearinghouse": CH.stats(),
    }


@app.get("/api/appointments")
def appointments():
    rows = db().rows("""
      SELECT a.id, a.started_at, a.ended_at, a.crisis, a.interactive_reason, cl.name AS clinician, c.first_name || ' ' || c.last_name AS client,
             round(extract(epoch FROM a.ended_at - a.started_at) / 60)::int AS minutes, (a.transcript IS NOT NULL) AS has_transcript,
             n.id AS note_id, n.status AS note_status, k.id AS claim_id, k.status AS claim_status
      FROM appointments a JOIN clinicians cl ON cl.id = a.clinician_id JOIN clients c ON c.id = a.client_id
      LEFT JOIN notes n ON n.appointment_id = a.id LEFT JOIN claims k ON k.note_id = n.id
      ORDER BY a.started_at DESC""")
    for r in rows:
        r["cpt"] = cpt.decide(r["minutes"], r["crisis"], bool(r["interactive_reason"])).as_dict()
    return rows


def appointment(aid: int):
    return db().one("""SELECT a.*, round(extract(epoch FROM a.ended_at - a.started_at) / 60)::int AS minutes, cl.name AS clinician,
                       c.first_name || ' ' || c.last_name AS client FROM appointments a JOIN clinicians cl ON cl.id = a.clinician_id
                       JOIN clients c ON c.id = a.client_id WHERE a.id = %s""", aid)


@app.get("/api/appointments/{aid}")
def appointment_detail(aid: int):
    a = appointment(aid)
    if not a:
        return fail(404, "no such appointment")
    note = db().one("SELECT id, status, body, source, content_sha256, signed_at, signed_by, redacted_transcript, token_map FROM notes WHERE appointment_id = %s", aid)
    out = {k: a[k] for k in ("id", "started_at", "ended_at", "minutes", "crisis", "interactive_reason", "clinician", "client")}
    out["transcript"] = a["transcript"]
    if a["transcript"]:
        red = phi.redact(a["transcript"], a["roster"])
        out["raw_segments"] = phi.segments(a["transcript"], red.alias)
        out["counts"] = red.counts()
    out["cpt"] = cpt.decide(a["minutes"], a["crisis"], bool(a["interactive_reason"])).as_dict()
    out["note"] = None
    if note:
        out["note"] = {**{k: note[k] for k in ("id", "status", "body", "source", "content_sha256", "signed_at", "signed_by")},
                       "redacted": note["redacted_transcript"],
                       "risk": bool(note["redacted_transcript"] and draft.RISK.search(note["redacted_transcript"])),
                       "audit": db().rows("SELECT at, actor, action, detail, sha256 FROM note_audit WHERE note_id = %s ORDER BY id", note["id"]),
                       "addenda": db().rows("SELECT at, author, body FROM note_addenda WHERE note_id = %s ORDER BY id", note["id"])}
    return out


class DraftIn(BaseModel):
    use_model: bool = True


@app.post("/api/appointments/{aid}/draft")
def make_draft(aid: int, body: DraftIn):
    a = appointment(aid)
    if not a or not a["transcript"]:
        return fail(404, "no transcript for this appointment")
    existing = db().one("SELECT id, status FROM notes WHERE appointment_id = %s", aid)
    if existing and existing["status"] == "signed":
        return fail(409, "note is already signed; add an addendum instead")
    with trace.span("draft", "redact + draft", use_model=body.use_model):
        res = draft.draft(a["transcript"], a["roster"], body.use_model)
    with db().tx() as s:
        if existing:
            nid = existing["id"]
            s.exec("UPDATE notes SET body=%s, redacted_transcript=%s, token_map=%s, source=%s, updated_at=now() WHERE id=%s",
                   res["body"], res["redacted"], json.dumps(res["mapping"]), res["source"], nid)
        else:
            nid = s.one("INSERT INTO notes (appointment_id, body, redacted_transcript, token_map, source) VALUES (%s,%s,%s,%s,%s) RETURNING id",
                        aid, res["body"], res["redacted"], json.dumps(res["mapping"]), res["source"])["id"]
        s.exec("INSERT INTO note_audit (note_id, actor, action, detail, sha256) VALUES (%s,%s,%s,%s,%s)", nid, "system",
               "drafted" if not existing else "redrafted", f"{res['source']} drafted from a transcript with {sum(res['counts'].values())} identifiers masked",
               sha(res["body"]))
    return {"note_id": nid, "raw_segments": res["raw_segments"], "redacted": res["redacted"], "counts": res["counts"], "body": res["body"], "source": res["source"],
            "why": res["why"], "risk": res["risk"], "model_received_bytes": len(res["model_prompt"].encode()) if res["model_prompt"] else 0,
            "cpt": cpt.decide(a["minutes"], a["crisis"], bool(a["interactive_reason"])).as_dict()}


class NoteIn(BaseModel):
    body: str
    actor: str = "clinician"


@app.put("/api/notes/{nid}")
def edit_note(nid: int, body: NoteIn):
    try:
        with db().tx() as s:
            n = s.exec("UPDATE notes SET body=%s, updated_at=now() WHERE id=%s", body.body, nid)
            if not n:
                return fail(404, "no such note")
            s.exec("INSERT INTO note_audit (note_id, actor, action, detail, sha256) VALUES (%s,%s,'edited','clinician edit',%s)", nid, body.actor, sha(body.body))
    except psycopg.errors.CheckViolation as e:
        msg = str(e).strip().splitlines()[0]
        db().exec("INSERT INTO note_audit (note_id, actor, action, detail) VALUES (%s,%s,'edit refused',%s)", nid, body.actor, "blocked by the database trigger")
        return fail(409, msg, enforced_by="trigger notes_lock in PostgreSQL, not application code")
    return {"ok": True}


class SignIn(BaseModel):
    actor: str = "clinician"
    ack_risk: bool = False


@app.post("/api/notes/{nid}/sign")
def sign_note(nid: int, body: SignIn):
    n = db().one("SELECT id, status, body, redacted_transcript FROM notes WHERE id = %s", nid)
    if not n:
        return fail(404, "no such note")
    if n["status"] == "signed":
        return fail(409, "already signed")
    if n["redacted_transcript"] and draft.RISK.search(n["redacted_transcript"]) and not body.ack_risk:
        return fail(422, "the transcript contains risk language: confirm you completed a risk assessment before signing", needs_ack=True)
    digest = sha(n["body"])
    with db().tx() as s:
        s.exec("UPDATE notes SET status='signed', signed_at=now(), signed_by=%s, content_sha256=%s WHERE id=%s", body.actor, digest, nid)
        s.exec("INSERT INTO note_audit (note_id, actor, action, detail, sha256) VALUES (%s,%s,'signed','signed and locked',%s)", nid, body.actor, digest)
    return {"ok": True, "sha256": digest}


class AddendumIn(BaseModel):
    body: str
    author: str = "clinician"


@app.post("/api/notes/{nid}/addendum")
def addendum(nid: int, body: AddendumIn):
    n = db().one("SELECT status FROM notes WHERE id = %s", nid)
    if not n or n["status"] != "signed":
        return fail(409, "addenda attach to signed notes")
    with db().tx() as s:
        s.exec("INSERT INTO note_addenda (note_id, author, body) VALUES (%s,%s,%s)", nid, body.author, body.body)
        s.exec("INSERT INTO note_audit (note_id, actor, action, detail, sha256) VALUES (%s,%s,'addendum','addendum added; original untouched',%s)",
               nid, body.author, sha(body.body))
    return {"ok": True}


@app.get("/api/cpt")
def cpt_decide(minutes: int, crisis: bool = False, interactive: bool = False):
    return {"minutes": minutes, **cpt.decide(max(0, min(minutes, 600)), crisis, interactive).as_dict()}


@app.get("/api/cpt/rules")
def cpt_rules():
    return {"rules": cpt.RULES, "fees_cents": cpt.FEES_CENTS}


@app.get("/api/billable")
def billable():
    rows = db().rows("""SELECT n.id AS note_id, a.id AS appointment_id, c.first_name || ' ' || c.last_name AS client, cl.name AS clinician, c.payer_code,
                        p.name AS payer, round(extract(epoch FROM a.ended_at - a.started_at) / 60)::int AS minutes, a.crisis, a.interactive_reason, a.started_at
                        FROM notes n JOIN appointments a ON a.id = n.appointment_id JOIN clients c ON c.id = a.client_id
                        JOIN clinicians cl ON cl.id = a.clinician_id LEFT JOIN payers p ON p.code = c.payer_code
                        WHERE n.status = 'signed' AND NOT EXISTS (SELECT 1 FROM claims k WHERE k.note_id = n.id) ORDER BY (c.payer_code !~ '^[0-9]{5}$'), a.started_at DESC""")
    for r in rows:
        r["cpt"] = cpt.decide(r["minutes"], r["crisis"], bool(r["interactive_reason"])).as_dict()
    return rows


class ClaimIn(BaseModel):
    note_id: int
    flaky: bool = False


def claim_json(row: dict) -> dict:
    lines = db().rows("SELECT line_no, cpt, units, charge_cents FROM claim_lines WHERE claim_id = %s ORDER BY line_no", row["id"])
    return {**{k: row[k] for k in ("id", "ccn", "status", "payer_code", "billed_cents", "note_id")}, "lines": lines}


def _insert_claim(s, n: dict, body, key: str, req_hash: str, billed: int):
    if s.one("SELECT 1 FROM claims WHERE note_id = %s", body.note_id):
        return None
    return s.one("""WITH nx AS (SELECT nextval('claims_id_seq') AS id)
                    INSERT INTO claims (id, clinician_id, client_id, note_id, idempotency_key, request_sha256, ccn, status, payer_code, billed_cents)
                    SELECT nx.id, %s, %s, %s, %s, %s, 'PDC' || lpad(nx.id::text, 7, '0'), 'pending', %s, %s FROM nx
                    ON CONFLICT (clinician_id, idempotency_key) WHERE idempotency_key IS NOT NULL DO NOTHING RETURNING *""",
                 n["clinician_id"], n["client_id"], body.note_id, key, req_hash, n["payer_code"], billed)


@app.post("/api/claims")
def create_claim(body: ClaimIn, idempotency_key: str | None = Header(default=None)):
    if not idempotency_key:
        return fail(400, "Idempotency-Key header is required")
    d = db()
    n = d.one("""SELECT n.id, n.status, a.clinician_id, a.crisis, a.interactive_reason, c.id AS client_id, c.payer_code,
                 round(extract(epoch FROM a.ended_at - a.started_at) / 60)::int AS minutes
                 FROM notes n JOIN appointments a ON a.id = n.appointment_id JOIN clients c ON c.id = a.client_id WHERE n.id = %s""", body.note_id)
    if not n:
        return fail(404, "no such note")
    req_hash = sha(f"note:{body.note_id}")
    existing = d.one("SELECT * FROM claims WHERE clinician_id = %s AND idempotency_key = %s", n["clinician_id"], idempotency_key)
    if existing and existing["request_sha256"] != req_hash:
        return fail(422, "this Idempotency-Key was already used with a different request")
    replayed = existing is not None
    if not existing:
        if n["status"] != "signed":
            return fail(409, "sign the note before billing it")
        decision = cpt.decide(n["minutes"], n["crisis"], bool(n["interactive_reason"]))
        if not decision.billable:
            return fail(422, decision.reason)
        billed = sum(x["charge_cents"] for x in decision.lines)
        try:
            with d.tx() as s:
                row = _insert_claim(s, n, body, idempotency_key, req_hash, billed)
                if row:
                    for i, ln in enumerate(decision.lines, 1):
                        s.exec("INSERT INTO claim_lines VALUES (%s,%s,%s,%s,%s)", row["id"], i, ln["cpt"], ln["units"], ln["charge_cents"])
        except psycopg.errors.UniqueViolation:
            row = None
        existing = row or d.one("SELECT * FROM claims WHERE clinician_id = %s AND idempotency_key = %s", n["clinician_id"], idempotency_key)
        if existing is None:
            other = d.one("SELECT id, ccn FROM claims WHERE note_id = %s", body.note_id)
            return fail(409, f"this note is already billed by claim {other['ccn']} under a different key", claim_id=other["id"])
        replayed = existing["request_sha256"] == req_hash and row is None
    claim = existing
    if claim["status"] == "pending":
        try:
            with trace.span("clearinghouse", f"submit {claim['ccn']}", payer_code=claim["payer_code"], flaky=body.flaky):
                ack = CH.submit(claim["ccn"], claim["payer_code"], claim["billed_cents"], lose_first_response=body.flaky)
        except LostResponse as e:
            return fail(504, f"timeout: {e}", retry_with_same_key=True, claim_id=claim["id"])
        except Rejected as e:
            d.exec("DELETE FROM claims WHERE id = %s AND status = 'pending'", claim["id"])
            return fail(502, f"clearinghouse rejected the claim: {e.code} {e.message}", code=e.code, upstream_message=e.message)
        d.exec("UPDATE claims SET status='submitted', submitted_at=now() WHERE id=%s AND status='pending'", claim["id"])
        claim = d.one("SELECT * FROM claims WHERE id = %s", claim["id"])
        out = claim_json(claim)
        out.update(replayed=replayed, clearinghouse_ack=ack["ack"], clearinghouse_saw_duplicate=ack["duplicate"])
        return out
    return {**claim_json(claim), "replayed": True}


@app.get("/api/clearinghouse")
def clearinghouse():
    return {**CH.stats(), "claims_in_app": db().one("SELECT count(*) n FROM claims WHERE source = 'app' AND status <> 'pending'")["n"]}


@app.get("/api/claims")
def claims():
    return db().rows("""SELECT k.id, k.ccn, k.status, k.billed_cents, k.allowed_cents, k.paid_cents, k.patient_resp_cents, k.denial_code, k.denial_text,
                        k.submitted_at, k.source, c.first_name || ' ' || c.last_name AS client, cl.name AS clinician, p.name AS payer,
                        (SELECT string_agg(l.cpt || CASE WHEN l.units > 1 THEN ' x' || l.units ELSE '' END, ' + ' ORDER BY l.line_no)
                         FROM claim_lines l WHERE l.claim_id = k.id) AS codes
                        FROM claims k JOIN clients c ON c.id = k.client_id JOIN clinicians cl ON cl.id = k.clinician_id
                        LEFT JOIN payers p ON p.code = k.payer_code WHERE k.source <> 'legacy_import' ORDER BY k.submitted_at DESC NULLS LAST, k.id DESC""")


@app.get("/api/remittances")
def remittances():
    return db().rows("""SELECT e.file_id, e.received_at, jsonb_array_length(e.payload) AS lines,
                        (SELECT count(*) FROM remittance_lines r WHERE r.file_id = e.file_id) AS ingested FROM era_inbox e ORDER BY e.file_id""")


@app.post("/api/remittances/{file_id}/ingest")
def ingest(file_id: str):
    f = db().one("SELECT payload, received_at FROM era_inbox WHERE file_id = %s", file_id)
    if not f:
        return fail(404, "no such remittance file")
    new = dup = 0
    with db().tx() as s:
        for i, ln in enumerate(f["payload"], 1):
            row = s.one("""INSERT INTO remittance_lines (file_id, line_no, ccn, billed_cents, allowed_cents, paid_cents, patient_resp_cents, carc, reason, received_at)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (file_id, line_no) DO NOTHING RETURNING line_no""",
                        file_id, i, ln["ccn"], ln["billed_cents"], ln["allowed_cents"], ln["paid_cents"], ln["patient_resp_cents"], ln["carc"], ln["reason"],
                        f["received_at"])
            new, dup = (new + 1, dup) if row else (new, dup + 1)
        s.exec("""UPDATE claims c SET allowed_cents = r.allowed_cents, paid_cents = r.paid_cents, patient_resp_cents = r.patient_resp_cents,
                  denial_code = r.carc, denial_text = r.reason,
                  status = CASE WHEN r.paid_cents = 0 THEN 'denied' WHEN r.paid_cents + r.patient_resp_cents < r.allowed_cents THEN 'partial' ELSE 'paid' END
                  FROM remittance_lines r WHERE r.ccn = c.ccn AND r.file_id = %s AND c.status IN ('submitted', 'paid', 'partial', 'denied')""", file_id)
    return {"file_id": file_id, "new_lines": new, "duplicate_lines": dup, "claims_in_app": db().one("SELECT count(*) n FROM claims WHERE source = 'app'")["n"]}


@app.get("/api/reconciliation")
def reconciliation():
    d = db()
    unmatched = d.rows("""SELECT r.file_id, r.ccn, r.paid_cents, r.billed_cents FROM remittance_lines r
                          WHERE NOT EXISTS (SELECT 1 FROM claims c WHERE c.ccn = r.ccn)""")
    waiting = d.rows("""SELECT c.ccn, c.billed_cents, floor(extract(epoch FROM now() - c.submitted_at) / 86400)::int AS days FROM claims c
                        WHERE c.source <> 'legacy_import' AND c.status = 'submitted' ORDER BY c.submitted_at""")
    t = d.one("""SELECT coalesce(sum(paid_cents),0)::int paid, coalesce(sum(patient_resp_cents),0)::int patient,
                 coalesce(sum(greatest(allowed_cents - paid_cents - patient_resp_cents, 0)) FILTER (WHERE status = 'partial'),0)::int underpaid,
                 coalesce(sum(billed_cents) FILTER (WHERE status = 'denied'),0)::int denied,
                 coalesce(sum(billed_cents) FILTER (WHERE status = 'submitted'),0)::int waiting
                 FROM claims WHERE source <> 'legacy_import'""")
    return {"totals": t, "unmatched_remittance": unmatched, "awaiting_remittance": waiting}


@app.get("/api/claims/aging")
def aging(clinician_id: int = 1):
    with trace.span("decision", "aging report", clinician_id=clinician_id):
        rows = db().rows(AGING_SQL, clinician_id)
    return {"clinician_id": clinician_id, "rows": rows, "count": len(rows)}


def plan_for(clinician_id: int) -> dict:
    with db().conn() as s:
        lines = [r["QUERY PLAN"] for r in s.rows("EXPLAIN (ANALYZE, BUFFERS) " + AGING_SQL, clinician_id)]
    text = "\n".join(lines)
    ex = re.search(r"Execution Time: ([\d.]+) ms", text)
    return {"sql": AGING_SQL.replace("%s", str(clinician_id)), "plan": text, "execution_ms": float(ex.group(1)) if ex else None,
            "uses_index": "claims_aging" in text, "indexed": STATE["indexed"], "table_rows": db().one("SELECT count(*) n FROM claims")["n"]}


@app.get("/api/perf/plan")
def perf_plan(clinician_id: int = 1):
    return plan_for(clinician_id)


class IndexIn(BaseModel):
    action: str


@app.post("/api/perf/index")
def perf_index(body: IndexIn):
    d = db()
    if body.action == "create":
        t0 = time.perf_counter()
        d.exec("DROP INDEX IF EXISTS claims_aging")
        d.exec(INDEX_SQL)
        d.exec("ANALYZE claims")
        STATE["indexed"] = True
        built = (time.perf_counter() - t0) * 1000
    elif body.action == "drop":
        d.exec("DROP INDEX IF EXISTS claims_aging")
        d.exec("ANALYZE claims")
        STATE["indexed"] = False
        built = 0.0
    else:
        return fail(422, "action is create or drop")
    return {"indexed": STATE["indexed"], "build_ms": round(built, 1), "ddl": INDEX_SQL}


@app.get("/api/perf/summary")
def perf_summary():
    return db().rows("""SELECT route, CASE WHEN route = '/api/claims/aging' THEN index_state ELSE 'n/a' END AS index_state, count(*)::int AS n,
                        round((percentile_cont(0.5) WITHIN GROUP (ORDER BY ms))::numeric, 1)::float AS p50,
                        round((percentile_cont(0.95) WITHIN GROUP (ORDER BY ms))::numeric, 1)::float AS p95,
                        round(max(ms)::numeric, 1)::float AS max FROM request_log
                        WHERE ts > now() - interval '3 hours' GROUP BY 1, 2 ORDER BY (route = '/api/claims/aging') DESC, 2 DESC, n DESC""")


@app.post("/api/perf/clear")
def perf_clear():
    db().exec("DELETE FROM request_log")
    return {"ok": True}


@app.get("/api/traces")
def traces(errors: bool = False, all: bool = False):  # noqa: A002
    where = "WHERE status >= 400" if errors else "" if all else "WHERE method <> 'GET' OR status >= 400"
    return db().rows(f"SELECT trace_id, ts, method, path, status, round(ms::numeric, 1)::float AS ms, error FROM request_log {where} ORDER BY id DESC LIMIT 12")


def diagnose(row: dict) -> dict | None:
    err = next((s for s in row["spans"] if s.get("error")), None)
    if not err:
        return None
    out = {"span": err["name"], "message": err["error"], "kind": err["kind"]}
    m = re.search(r"unknown payer id '(\d+)'", err["error"])
    if m:
        fix = db().rows("SELECT code, name FROM payers WHERE ltrim(code, '0') = ltrim(%s, '0')", m.group(1))
        affected = db().rows("SELECT id, first_name || ' ' || last_name AS client, payer_code FROM clients WHERE payer_code !~ '^[0-9]{5}$'")
        out.update(cause=f"The client's payer_code is '{m.group(1)}', five digits with the leading zeros lost (a spreadsheet import read it as a number). "
                         "The clearinghouse directory has no such id, so it rejected the claim; the API turned that into a 502.",
                   suggestion=(fix[0] if fix else None), affected_clients=affected,
                   fix_sql="UPDATE clients SET payer_code = lpad(payer_code, 5, '0') WHERE payer_code !~ '^[0-9]{5}$';\n"
                           "ALTER TABLE clients ADD CONSTRAINT payer_code_format CHECK (payer_code ~ '^[0-9]{5}$');")
    return out


@app.get("/api/traces/{tid}")
def trace_detail(tid: str):
    r = db().one("SELECT trace_id, ts, method, path, route, status, ms, spans, error FROM request_log WHERE trace_id = %s", tid)
    if not r:
        return fail(404, "no such trace")
    return {**r, "ms": round(r["ms"], 1), "diagnosis": diagnose(r)}


@app.get("/api/incident")
def incident():
    row = db().one("""SELECT n.id AS note_id, c.id AS client_id, c.first_name || ' ' || c.last_name AS client, c.payer_code FROM notes n
                      JOIN appointments a ON a.id = n.appointment_id JOIN clients c ON c.id = a.client_id
                      WHERE c.id = 12 AND n.status = 'signed' ORDER BY a.started_at DESC LIMIT 1""")
    claim = db().one("SELECT ccn FROM claims WHERE note_id = %s", row["note_id"]) if row else None
    return {**(row or {}), "claim": claim["ccn"] if claim else None,
            "constraint": bool(db().one("SELECT 1 FROM pg_constraint WHERE conname = 'payer_code_format'"))}


@app.post("/api/incident/fix")
def incident_fix():
    with db().tx() as s:
        n = s.exec("UPDATE clients SET payer_code = lpad(payer_code, 5, '0') WHERE payer_code !~ '^[0-9]{5}$'")
        s.exec("ALTER TABLE clients DROP CONSTRAINT IF EXISTS payer_code_format")
        s.exec("ALTER TABLE clients ADD CONSTRAINT payer_code_format CHECK (payer_code ~ '^[0-9]{5}$')")
    return {"repaired_clients": n, "constraint": "payer_code_format"}


@app.post("/api/reset")
def reset():
    d = db()
    d.exec("DROP INDEX IF EXISTS claims_aging")
    STATE["indexed"] = False
    seed.reset_small(d)
    CH.reset({r["code"] for r in d.rows("SELECT code FROM payers")})
    return {"ok": True}


