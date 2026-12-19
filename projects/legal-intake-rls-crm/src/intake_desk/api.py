"""FastAPI app. The browser sends X-User; the server signs an identity token; the database verifies it."""
from __future__ import annotations

import contextlib
import hashlib
import os
import re
import tempfile
import threading
import time
from datetime import date
from pathlib import Path

import psycopg
from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import agent, evalrun, migrate, perf, probes, trace
from .pg import Cluster, Db
from .seed import seed, uid

STATIC = Path(__file__).parent / "static"


class NewLead(BaseModel):
    name: str
    email: str
    phone: str
    message: str


class Edit(BaseModel):
    body: str


class Note(BaseModel):
    note: str = ""


class Sql(BaseModel):
    sql: str


class State:
    db: Db | None = None
    cluster: Cluster | None = None
    users: dict[str, dict] = {}
    ready = False
    started_at = 0.0
    seed_ms = 0.0
    rls_cache: dict | None = None
    rls_cache_at = 0.0
    version = ""


def warm(db: Db) -> None:
    """Runs the real agent on a few leads per firm so the board is not empty on first load."""
    for firm in ("harbor", "redwood", "mesa"):
        intake = uid("user", firm, "intake")
        admin = uid("user", firm, "admin")
        rows = db.admin_rows(
            "select l.id from leads l join firms f on f.id = l.firm_id where f.slug = %s and l.stage = 'new' "
            "and l.id not in (select lead_id from eval_gold where false) order by l.created_at desc offset 4 limit 14", firm)
        done = 0
        for r in rows:
            lead = str(r["id"])
            try:
                a = agent.run(db, intake, lead)
            except Exception:  # noqa: BLE001
                continue
            if a["conflict"]["flagged"]:
                continue
            if done % 3 != 2:
                with contextlib.suppress(Exception):
                    agent.approve(db, admin, a["draft_id"])
            done += 1


def build_state(root: Path) -> None:
    t0 = time.perf_counter()
    cluster = Cluster(root)
    cluster.start()
    db = Db(cluster)
    migrate.apply_startup(db)
    seed(db)
    db.open_app_pool()
    warm(db)
    State.cluster, State.db = cluster, db
    State.version = cluster.version()
    State.users = {r["user_id"].__str__(): {"id": str(r["user_id"]), "name": r["name"], "role": r["role"], "firm": r["firm"], "slug": r["slug"]}
                   for r in db.admin_rows("select m.user_id, m.name, m.role, f.name as firm, f.slug from members m join firms f on f.id = m.firm_id order by f.slug, m.role")}
    State.seed_ms = (time.perf_counter() - t0) * 1000
    State.started_at = time.time()
    State.ready = True

    def lab():
        try:
            State.rls_cache = perf.rls_lab(db, uid("user", "harbor", "admin"))
            State.rls_cache_at = time.time()
        except Exception:  # noqa: BLE001
            pass
    threading.Thread(target=lab, daemon=True).start()


def create_app(root: Path | None = None) -> FastAPI:
    pgroot = Path(root or os.environ.get("PGROOT") or Path(tempfile.gettempdir()) / "intake-desk-pg")

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI):
        build_state(pgroot)
        yield
        if State.db:
            State.db.close()
        if State.cluster:
            State.cluster.stop()
        State.ready = False

    app = FastAPI(title="Legal intake CRM on PostgreSQL RLS", lifespan=lifespan)

    @app.middleware("http")
    async def tracing(request: Request, call_next):
        t = trace.start(request.method, request.url.path, request.headers.get("x-user"))
        try:
            resp = await call_next(request)
        except Exception:
            trace.finish(t, 500)
            raise
        trace.finish(t, resp.status_code)
        resp.headers["X-Trace-Id"] = t.id
        return resp

    @app.exception_handler(agent.Forbidden)
    async def _forbidden(_, e: agent.Forbidden):
        return JSONResponse({"error": str(e), "detail": e.detail, "diagnosis": diagnose(e)}, status_code=403)

    @app.exception_handler(agent.Conflict)
    async def _conflict(_, e):
        return JSONResponse({"error": str(e)}, status_code=409)

    @app.exception_handler(agent.NotFound)
    async def _nf(_, e):
        return JSONResponse({"error": str(e)}, status_code=404)

    @app.exception_handler(psycopg.errors.QueryCanceled)
    async def _timeout(_, e):
        return JSONResponse({"error": "statement timed out"}, status_code=504)

    def db() -> Db:
        if not State.ready or State.db is None:
            raise HTTPException(503, "starting")
        return State.db

    def user(x_user: str | None) -> str:
        if not x_user or x_user not in State.users:
            raise HTTPException(401, "send X-User with one of the ids from /api/users")
        return x_user

    def diagnose(e: agent.Forbidden) -> dict | None:
        d = e.detail
        table = d.get("table")
        if not table:
            m = re.search(r'table "(\w+)"', d.get("db_error", ""))
            table = m.group(1) if m else None
        if not table or not State.ready:
            return None
        pols = State.db.admin_rows("select policyname, cmd, qual, with_check from pg_policies where tablename = %s order by cmd, policyname", table)
        return {"table": table, "policies": [{"name": p["policyname"], "cmd": p["cmd"], "using": p["qual"], "with_check": p["with_check"]} for p in pols]}

    @app.get("/health")
    def health():
        if not State.ready:
            raise HTTPException(503, "starting")
        return {"ok": True, "postgres": State.version}

    @app.get("/api/users")
    def users():
        db()
        return list(State.users.values())

    @app.get("/api/overview")
    def overview(x_user: str | None = Header(None)):
        d = db()
        u = user(x_user)
        with d.as_user(u, read_only=True) as s:
            me = s.rows("select m.name, m.role, f.name as firm, f.slug, f.state, f.phone from members m join firms f on f.id = m.firm_id where m.user_id = app.uid()")[0]
            board = s.rows("select stage, n from lead_board")
            mine = s.one("select count(*) as n from leads")["n"]
        tot = d.admin_rows("select (select count(*) from leads) as leads, (select count(*) from activities) as activities, "
                           "(select count(*) from firms) as firms, (select count(*) from pg_policies where schemaname = 'public') as policies, "
                           "(select count(*) from schema_migrations) as migrations")[0]
        recent = [t for t in trace.recent(100) if t["path"].startswith("/api/")]
        ms = [t["ms"] for t in recent]
        return {"me": me, "board": board, "visible_leads": mine, "database": tot, "postgres": State.version,
                "requests": {"n": len(ms), "p50": round(trace.percentile(ms, 50), 1), "p95": round(trace.percentile(ms, 95), 1)},
                "model_enabled": bool(os.environ.get("LLM_GATEWAY_URL")), "uptime_s": int(time.time() - State.started_at),
                "boot_ms": int(State.seed_ms), "as_of": date.today().isoformat(),
                "guided": {k: uid("lead", me["slug"], k) for k in ("clean", "conflict", "expired", "inject")},
                "other_lead": uid("lead", "redwood" if me["slug"] != "redwood" else "harbor", "clean")}

    @app.get("/api/leads")
    def leads(x_user: str | None = Header(None), stage: str | None = None, q: str | None = None,
              limit: int = Query(25, le=100), offset: int = 0, mode: str = "batched"):
        d = db()
        u = user(x_user)
        where, params = [], []
        if stage:
            where.append("l.stage = %s")
            params.append(stage)
        if q:
            where.append("l.search @@ websearch_to_tsquery('english', %s)")
            params.append(q[:80])
        w = ("where " + " and ".join(where)) if where else ""
        cols = ("l.id, l.name, l.case_type, l.stage, l.score, l.created_at, l.opposing_party, l.conflict_status, "
                "l.sol_deadline, to_jsonb(l)->>'priority' as priority")
        with d.as_user(u, read_only=True) as s:
            total = s.one(f"select count(*) as n from leads l {w}", *params)["n"]
            if mode == "naive":
                rows = s.rows(f"select {cols} from leads l {w} order by l.created_at desc limit %s offset %s", *params, limit, offset)
                for r in rows:
                    got = s.rows("select status from drafts where lead_id = %s order by created_at desc limit 1", r["id"])
                    r["draft_status"] = got[0]["status"] if got else None
            else:
                rows = s.rows(f"select {cols}, d.status as draft_status from leads l left join lateral "
                              "(select status from drafts where lead_id = l.id order by created_at desc limit 1) d on true "
                              f"{w} order by l.created_at desc limit %s offset %s", *params, limit, offset)
        for r in rows:
            r["id"] = str(r["id"])
        return {"total": total, "rows": rows, "mode": mode}

    @app.get("/api/leads/{lead_id}")
    def lead_detail(lead_id: str, x_user: str | None = Header(None)):
        d = db()
        u = user(x_user)
        with d.as_user(u, read_only=True) as s:
            who = agent.member(s)
            rows = s.rows("select to_jsonb(l) - 'search' as j from leads l where id = %s", lead_id)
            if not rows:
                raise agent.NotFound("lead not found")
            lead = rows[0]["j"]
            firm = s.rows("select id, slug, name, phone, state from firms where id = %s", lead["firm_id"])[0]
            registry = s.rows("select party, matter from conflicts_registry where firm_id = %s", lead["firm_id"])
            timeline = s.rows("select kind, body, created_at from activities where lead_id = %s order by created_at desc limit 12", lead_id)
            current = s.rows("select id, body, author, status, citations, facts, created_at from drafts where lead_id = %s and status = 'pending' order by id desc limit 1", lead_id)
            history = s.rows("select id, author, status, created_at, decided_at from drafts where lead_id = %s order by id desc limit 6", lead_id)
            audit = s.rows("select id, actor_name, action, detail, at from audit_log where entity_id = %s order by id desc limit 8", lead_id)
            a = None
            if current or lead.get("case_type"):
                a = agent.analyze(s, {**lead, "incident_date": date.fromisoformat(lead["incident_date"]) if lead.get("incident_date") else None}, firm, registry, date.today())
        out = {"lead": lead, "firm": firm, "me": who, "timeline": timeline, "audit": audit, "history": history, "analysis": a}
        if current:
            c = current[0]
            out["draft"] = {"id": c["id"], "body": c["body"], "author": c["author"], "citations": c["citations"],
                            "preview": agent.hydrate(c["body"], lead["name"])}
        return out

    @app.post("/api/leads")
    def new_lead(body: NewLead, x_user: str | None = Header(None)):
        return agent.create_lead(db(), user(x_user), body.name, body.email, body.phone, body.message)

    @app.post("/api/leads/{lead_id}/agent")
    def run_agent(lead_id: str, x_user: str | None = Header(None)):
        return agent.run(db(), user(x_user), lead_id)

    @app.post("/api/leads/{lead_id}/model-draft")
    def model_draft(lead_id: str, x_user: str | None = Header(None)):
        return agent.model_draft(db(), user(x_user), lead_id)

    @app.post("/api/leads/{lead_id}/clear-conflict")
    def clear(lead_id: str, x_user: str | None = Header(None)):
        return agent.clear_conflict(db(), user(x_user), lead_id)

    @app.post("/api/drafts/{draft_id}/approve")
    def approve(draft_id: int, x_user: str | None = Header(None)):
        return agent.approve(db(), user(x_user), draft_id)

    @app.post("/api/drafts/{draft_id}/reject")
    def reject(draft_id: int, body: Note, x_user: str | None = Header(None)):
        return agent.reject(db(), user(x_user), draft_id, body.note)

    @app.post("/api/drafts/{draft_id}/edit")
    def edit(draft_id: int, body: Edit, x_user: str | None = Header(None)):
        try:
            return agent.edit(db(), user(x_user), draft_id, body.body)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e

    @app.get("/api/audit")
    def audit_log(x_user: str | None = Header(None), limit: int = 14):
        d = db()
        u = user(x_user)
        with d.as_user(u, read_only=True) as s:
            rows = s.rows("select id, firm_id, actor, actor_name, action, entity, entity_id, detail::text as dt, prev_hash, hash, at from audit_log order by id")
        prev, bad = "", None
        for r in rows:
            want = hashlib.sha256(f"{prev}|{r['firm_id']}|{r['actor'] or ''}|{r['action']}|{r['entity']}|{r['entity_id']}|{r['dt']}".encode()).hexdigest()
            if r["prev_hash"] != prev or r["hash"] != want:
                bad = r["id"]
                break
            prev = r["hash"]
        tail = [{"id": r["id"], "actor": r["actor_name"], "action": r["action"], "entity": r["entity"], "entity_id": r["entity_id"][:8],
                 "hash": r["hash"][:12], "prev": r["prev_hash"][:12], "at": r["at"].isoformat()} for r in rows[-limit:]][::-1]
        return {"entries": len(rows), "verified": bad is None, "first_bad": bad, "tail": tail}

    @app.get("/api/isolation/probes")
    def run_probes(x_user: str | None = Header(None)):
        user(x_user)
        res = probes.probes(db())
        return {"probes": res, "passed": sum(p["ok"] for p in res), "total": len(res)}

    @app.get("/api/isolation/policies")
    def policies():
        rows = db().admin_rows("select tablename, policyname, cmd, qual, with_check from pg_policies where schemaname = 'public' and tablename not like 'perf_%%' order by tablename, cmd, policyname")
        fn = db().admin_rows("select proname, prosecdef, pg_get_functiondef(p.oid) as def from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'app' and proname in ('uid', 'my_firms') order by proname")
        return {"policies": rows, "functions": fn}

    DENY = re.compile(r"set_config|pg_sleep|pg_read|pg_ls|lo_|copy\b|dblink|pg_terminate|pg_cancel|;\s*\S|--|/\*", re.I)

    @app.post("/api/isolation/query")
    def query(body: Sql, x_user: str | None = Header(None)):
        d = db()
        u = user(x_user)
        sql = body.sql.strip().rstrip(";")
        if not re.match(r"(select|with|explain)\b", sql, re.I) or len(sql) > 600 or DENY.search(sql):
            raise HTTPException(422, "one read-only SELECT or EXPLAIN, up to 600 characters, no comments")
        try:
            with d.as_user(u, read_only=True, timeout_ms=3000) as s:
                cur = s.c.execute(sql)
                cols = [c.name for c in cur.description or []]
                rows = cur.fetchmany(100)
        except psycopg.Error as e:
            return {"error": f"{getattr(e.diag, 'sqlstate', '')} {str(e).strip().splitlines()[0]}"}
        return {"columns": cols, "rows": [[None if v is None else str(v)[:120] for v in r.values()] for r in rows]}

    @app.get("/api/migrations")
    def migrations():
        return {"migrations": migrate.status(db()), "postgres": State.version}

    def with_load(version: int, fn):
        d = db()
        stats = {"reads": [], "writes": []}
        stop = threading.Event()
        harbor = uid("user", "harbor", "admin")
        lead = uid("lead", "harbor", "clean")

        def reader():
            while not stop.is_set():
                t0 = time.perf_counter()
                try:
                    with d.as_user(harbor, read_only=True, timeout_ms=10000) as s:
                        if version == 4:
                            s.rows(perf.TIMELINE_SQL, lead)
                        else:
                            s.rows("select id, name, stage from leads order by created_at desc limit 25")
                    stats["reads"].append((time.perf_counter() - t0) * 1000)
                except Exception:  # noqa: BLE001
                    stats["reads"].append(10000.0)
                time.sleep(0.004)

        def writer():
            while not stop.is_set():
                t0 = time.perf_counter()
                try:
                    with d.as_user(harbor, timeout_ms=10000) as s:
                        if version == 4:
                            s.exec("insert into activities (firm_id, lead_id, kind, body) select firm_id, id, 'note', 'live write during migration' from leads where id = %s", lead)
                        else:
                            s.exec("update leads set stage = stage where id = %s", lead)
                    stats["writes"].append((time.perf_counter() - t0) * 1000)
                except Exception:  # noqa: BLE001
                    stats["writes"].append(10000.0)
                time.sleep(0.01)

        threads = [threading.Thread(target=reader, daemon=True), threading.Thread(target=writer, daemon=True)]
        for t in threads:
            t.start()
        time.sleep(0.15)
        try:
            res = fn()
        finally:
            stop.set()
            for t in threads:
                t.join(timeout=5)

        def summ(v):
            return {"n": len(v), "p50": round(trace.percentile(v, 50), 1), "p95": round(trace.percentile(v, 95), 1), "max": round(max(v), 1) if v else 0}
        res["load"] = {"reads": summ(stats["reads"]), "writes": summ(stats["writes"])}
        return res

    @app.post("/api/migrations/{version}/{action}")
    def migration_action(version: int, action: str, x_user: str | None = Header(None)):
        d = db()
        user(x_user)
        if version not in migrate.HELD or action not in ("apply", "rollback"):
            raise HTTPException(422, "only the held migrations (4 and 5) can be applied or rolled back from here")
        with migrate.LOCK, perf.LOCK:
            return with_load(version, lambda: migrate.apply_one(d, version) if action == "apply" else migrate.rollback_one(d, version))

    @app.post("/api/perf/timeline")
    def perf_timeline(x_user: str | None = Header(None)):
        d = db()
        u = user(x_user)
        slug = State.users[u]["slug"]
        return perf.timeline(d, u, uid("lead", slug, "clean"))

    @app.post("/api/perf/rls")
    def perf_rls(x_user: str | None = Header(None), cached: bool = False):
        d = db()
        u = user(x_user)
        if cached and State.rls_cache:
            return {**State.rls_cache, "measured_ago_s": int(time.time() - State.rls_cache_at), "cached": True}
        res = perf.rls_lab(d, u)
        State.rls_cache, State.rls_cache_at = res, time.time()
        return {**res, "measured_ago_s": 0, "cached": False}

    @app.post("/api/perf/nplus1")
    def perf_nplus1(x_user: str | None = Header(None)):
        return perf.nplus1(db(), user(x_user))

    @app.get("/api/traces")
    def traces():
        recent = trace.recent(80)
        ms = [t["ms"] for t in recent if t["path"].startswith("/api/")]
        return {"recent": recent, "p50": round(trace.percentile(ms, 50), 1), "p95": round(trace.percentile(ms, 95), 1), "n": len(ms)}

    @app.get("/api/traces/{tid}")
    def trace_one(tid: str):
        t = trace.get(tid)
        if not t:
            raise HTTPException(404, "trace not found (the ring buffer holds the last 300 requests)")
        return t

    @app.post("/api/debug/fail/{kind}")
    def debug_fail(kind: str):
        d = db()
        harbor_admin, harbor_viewer, harbor_intake = (uid("user", "harbor", r) for r in ("admin", "viewer", "intake"))
        if kind == "viewer-agent":
            agent.run(d, harbor_viewer, uid("lead", "harbor", "clean"))
        elif kind == "cross-firm-insert":
            try:
                with d.as_user(harbor_admin) as s:
                    s.exec("insert into leads (id, firm_id, name, email, phone, source, message, state) values (gen_random_uuid(), %s, 'Probe', 'p@example.com', '000', 'api', 'probe', 'WA')", uid("firm", "redwood"))
            except psycopg.errors.InsufficientPrivilege as e:
                raise agent.Forbidden("row-level security blocked this write", {"db_error": str(e).splitlines()[0], "table": "leads", "command": "insert"}) from e
        elif kind == "intake-clears-conflict":
            lead = uid("lead", "harbor", "conflict")
            try:
                with d.as_user(harbor_intake) as s:
                    s.exec("update leads set conflict_status = 'flagged' where id = %s", lead)
                    s.exec("update leads set conflict_status = 'cleared' where id = %s", lead)
            except psycopg.errors.InsufficientPrivilege as e:
                raise agent.Forbidden(str(e).splitlines()[0], {"db_error": str(e).splitlines()[0], "table": "leads", "command": "update"}) from e
        else:
            raise HTTPException(404, "unknown failure kind")
        return {"ok": True}

    @app.get("/api/eval")
    def run_eval():
        return evalrun.run(db())

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html", headers={"cache-control": "no-cache"})

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


app = create_app()
