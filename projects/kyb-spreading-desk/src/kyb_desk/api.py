"""HTTP API. The browser app and external callers use the same routes under /api/v1."""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import threading
import time
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import evalset, llm, memo
from .chart import ACCOUNTS, SECTION_ACCOUNTS
from .synth import SAMPLE_API_APPLICANT, WATCHLIST, applicant_text
from .workspace import DEMO_KEY, STEP_NAMES, TENANTS, WEBHOOK_SECRET, Workspace, now

app = FastAPI(title="KYB spreading desk", version="0.1.0", description="Synthetic demo. Every business, person and number is invented. Authenticate with `Authorization: Bearer " + DEMO_KEY + "` or use the browser session.")

_WS: dict[str, Workspace] = {}
_LOCK = threading.Lock()
MAX_WS = 300
TTL = 2 * 3600


def _gc() -> None:
    cutoff = time.time() - TTL
    for k in [k for k, w in _WS.items() if w.touched < cutoff]:
        del _WS[k]
    while len(_WS) > MAX_WS:
        del _WS[min(_WS, key=lambda k: _WS[k].touched)]


def workspace(request: Request, response: Response, authorization: str | None = Header(default=None)) -> Workspace:
    sid = request.cookies.get("kyb_sid")
    bearer = authorization.split(" ", 1)[1].strip() if authorization and authorization.lower().startswith("bearer ") else None
    if bearer and bearer != DEMO_KEY:
        raise HTTPException(401, "unknown API key; the demo key is shown on the API tab")
    key = "key" if bearer else sid
    with _LOCK:
        if key and key in _WS:
            w = _WS[key]
        elif bearer or request.url.path.endswith("/bootstrap"):
            key = key or secrets.token_hex(8)
            _gc()
            w = _WS[key] = Workspace(key)
            if not bearer:
                response.set_cookie("kyb_sid", key, max_age=TTL, httponly=True, samesite="lax")
        else:
            raise HTTPException(401, "no session: open the app first, or send the demo API key as a Bearer token")
        w.touched = time.time()
        return w


def case_row(ws: Workspace, cid: str):
    r = ws.q("SELECT * FROM cases WHERE id=?", (cid,))
    if not r:
        raise HTTPException(404, f"no case {cid}")
    return r[0]


def summary(ws: Workspace, cid: str) -> dict:
    row = case_row(ws, cid)
    res = ws.latest(cid)
    return {"id": cid, "name": row["name"], "tagline": row["tagline"], "source": row["source"], "outcome": res["outcome"] if res else None, "human": res["human"] if res else None,
            "steps": [{"id": s["id"], "status": s["status"]} for s in res["steps"]] if res else [], "reasons": [r["text"] for r in res["reasons"][:2]] if res else [], "tenant": res["tenant"] if res else None}


def detail(ws: Workspace, cid: str) -> dict:
    row = case_row(ws, cid)
    res = ws.latest(cid)
    sp = (res.get("spread") or {}) if res else {}
    spread = ws.spread_sql(cid, res["run_id"]) if sp else None
    fs = memo.facts(res, row["name"])
    m = ws.q("SELECT * FROM memos WHERE case_id=?", (cid,))
    mm = {"source": m[0]["source"], "text": m[0]["text"], "grounded": bool(m[0]["grounded"]), "note": m[0]["note"]} if m else {"source": "template", "text": memo.template(row["name"], fs), "grounded": True, "note": "written by code from the facts below"}
    audit = [dict(a) for a in ws.q("SELECT at,actor,action,detail FROM audit WHERE case_id=? ORDER BY id DESC LIMIT 40", (cid,))]
    return {"summary": summary(ws, cid), "applied": json.loads(row["applied"]), "owners": json.loads(row["owners"]), "doc": row["doc"], "result": res, "spread_sql": spread, "facts": fs, "memo": mm, "audit": audit,
            "deliveries": [dict(d) for d in ws.q("SELECT delivery,event,attempt,code,sig_ok,backoff_s,at,note FROM deliveries WHERE case_id=? ORDER BY id DESC LIMIT 12", (cid,))], "accounts": {s: [{"id": a, "name": ACCOUNTS[a]["name"]} for a in al] for s, al in SECTION_ACCOUNTS.items()}}


@app.get("/health")
def health() -> dict:
    return {"ok": True, "model": llm.configured()}




@app.get("/api/v1/bootstrap", tags=["session"])
def bootstrap(ws: Workspace = Depends(workspace)) -> dict:
    return {"tenant": ws.tenant, "tenants": {k: {"name": v["name"], "blurb": v["blurb"]} for k, v in TENANTS.items()}, "config": ws.configs, "steps": STEP_NAMES, "model": llm.configured(), "demo_key": DEMO_KEY, "webhook_secret": WEBHOOK_SECRET,
            "chaos": ws.chaos, "sink_mode": ws.sink_mode, "watchlist": len(WATCHLIST), "cases": [summary(ws, r["id"]) for r in ws.q("SELECT id FROM cases ORDER BY rowid")]}


@app.post("/api/v1/reset", tags=["session"])
def reset(request: Request, response: Response, ws: Workspace = Depends(workspace)) -> dict:
    with _LOCK:
        _WS.pop(ws.sid if ws.sid != "key" else "key", None)
    return {"ok": True}


@app.get("/api/v1/cases", tags=["cases"])
def list_cases(ws: Workspace = Depends(workspace)) -> list[dict]:
    return [summary(ws, r["id"]) for r in ws.q("SELECT id FROM cases ORDER BY rowid")]


@app.get("/api/v1/cases/{cid}", tags=["cases"])
def get_case(cid: str, ws: Workspace = Depends(workspace)) -> dict:
    return detail(ws, cid)


class Owner(BaseModel):
    name: str
    pct: float = Field(ge=0, le=100)
    kind: str = "person"
    country: str = "US"


class NewCase(BaseModel):
    name: str
    address: str
    ein_last4: str = Field(min_length=4, max_length=4)
    owners: list[Owner] = Field(min_length=1)
    document: str = Field(min_length=20, description="Prepared financial statements as printed text")


@app.get("/api/v1/samples/case", tags=["cases"], summary="A ready-to-post body for POST /cases")
def sample_case(ws: Workspace = Depends(workspace)) -> dict:
    a = SAMPLE_API_APPLICANT
    return {"name": a["applied"]["name"], "address": a["applied"]["address"], "ein_last4": a["applied"]["ein_last4"], "owners": a["owners"], "document": applicant_text(a)[0]}


@app.post("/api/v1/cases", status_code=201, tags=["cases"], summary="Create a case and run the workflow. Send an Idempotency-Key header to make retries safe.")
def create_case(body: NewCase, response: Response, ws: Workspace = Depends(workspace), idempotency_key: str | None = Header(default=None)) -> dict:
    bh = hashlib.sha256(body.model_dump_json().encode()).hexdigest()
    if idempotency_key:
        prev = ws.q("SELECT * FROM idem WHERE key=?", (idempotency_key,))
        if prev:
            if prev[0]["body_hash"] != bh:
                raise HTTPException(422, "this Idempotency-Key was used with a different body")
            response.headers["Idempotent-Replay"] = "true"
            return json.loads(prev[0]["response"])
    cid = re.sub(r"[^a-z0-9]+", "-", body.name.lower()).strip("-")[:40] or "case"
    n = 1
    base = cid
    while ws.q("SELECT 1 FROM cases WHERE id=?", (cid,)):
        n += 1
        cid = f"{base}-{n}"
    a = {"id": cid, "name": body.name, "tagline": "Submitted through the API", "applied": {"name": body.name, "address": body.address, "ein_last4": body.ein_last4}, "owners": [o.model_dump() for o in body.owners]}
    ws.add_case(a, "api", body.document)
    res = ws.run_case(cid, "api")
    out = {"id": cid, "outcome": res["outcome"], "steps": [{"id": s["id"], "status": s["status"], "summary": s["summary"]} for s in res["steps"]], "reasons": [r["text"] for r in res["reasons"]], "run_id": res["run_id"], "total_ms": res["total_ms"]}
    out["webhook"] = ws.deliver(cid, "case.screened", {"outcome": res["outcome"], "reasons": out["reasons"]})
    if idempotency_key:
        ws.x("INSERT INTO idem VALUES(?,?,?)", (idempotency_key, bh, json.dumps(out)))
    return out


@app.post("/api/v1/cases/{cid}/run", tags=["cases"])
def rerun(cid: str, ws: Workspace = Depends(workspace)) -> dict:
    case_row(ws, cid)
    ws.run_case(cid, "rerun")
    return detail(ws, cid)


class MapBody(BaseModel):
    account: str


@app.post("/api/v1/cases/{cid}/lines/{no}/map", tags=["review"])
def map_line(cid: str, no: int, body: MapBody, ws: Workspace = Depends(workspace)) -> dict:
    case_row(ws, cid)
    if body.account not in ACCOUNTS:
        raise HTTPException(422, f"unknown account {body.account}")
    ws.set_analyst(cid, "map", str(no), {"account": body.account})
    ws.audit(cid, "analyst", "line.mapped", f"line {no} -> {body.account}")
    ws.run_case(cid, "analyst mapping")
    return detail(ws, cid)


class FixBody(BaseModel):
    line: int
    year: int
    value: int


@app.post("/api/v1/cases/{cid}/fixes", tags=["review"])
def fix_amount(cid: str, body: FixBody, ws: Workspace = Depends(workspace)) -> dict:
    case_row(ws, cid)
    ws.set_analyst(cid, "fix", f"{body.line}:{body.year}", {"value": body.value})
    ws.audit(cid, "analyst", "amount.corrected", f"line {body.line}, {body.year}: set to {body.value:,}")
    ws.run_case(cid, "analyst correction")
    return detail(ws, cid)


class DispBody(BaseModel):
    owner: str
    watch_id: str
    decision: str = Field(pattern="^(false_positive|confirmed)$")
    reason: str = Field(min_length=3)


@app.post("/api/v1/cases/{cid}/screening", tags=["review"])
def disposition(cid: str, body: DispBody, ws: Workspace = Depends(workspace)) -> dict:
    case_row(ws, cid)
    ws.set_analyst(cid, "disp", f"{body.owner}|{body.watch_id}", {"decision": body.decision, "reason": body.reason})
    ws.audit(cid, "analyst", "screening.disposed", f"{body.owner} vs {body.watch_id}: {body.decision} ({body.reason})")
    ws.run_case(cid, "analyst disposition")
    return detail(ws, cid)


class SuggestBody(BaseModel):
    use_model: bool = False


@app.post("/api/v1/cases/{cid}/suggest", tags=["review"])
def suggest(cid: str, body: SuggestBody, ws: Workspace = Depends(workspace)) -> dict:
    case_row(ws, cid)
    return ws.suggest_mappings(cid, body.use_model)


@app.post("/api/v1/cases/{cid}/memo", tags=["review"])
def make_memo(cid: str, body: SuggestBody, ws: Workspace = Depends(workspace)) -> dict:
    row = case_row(ws, cid)
    res = ws.latest(cid)
    fs = memo.facts(res, row["name"])
    tpl = memo.template(row["name"], fs)
    if not body.use_model:
        ws.x("INSERT OR REPLACE INTO memos VALUES(?,?,?,?,?)", (cid, "template", tpl, 1, "written by code from the facts"))
        return detail(ws, cid)
    t0 = time.perf_counter()
    try:
        text, meta = memo.draft_with_model(row["name"], fs, ws.sid)
        ok, why = memo.grounded(text, fs)
        ws.x("INSERT INTO model_calls(at,purpose,ms,ok,accepted,tokens_in,tokens_out,note) VALUES(?,?,?,?,?,?,?,?)", (now(), "memo", meta["ms"], 1, int(ok), meta["tokens_in"], meta["tokens_out"], why))
        if ok:
            ws.x("INSERT OR REPLACE INTO memos VALUES(?,?,?,?,?)", (cid, "model", text.strip(), 1, f"drafted by the model in {meta['ms']} ms; {why}"))
        else:
            ws.x("INSERT OR REPLACE INTO memos VALUES(?,?,?,?,?)", (cid, "template", tpl, 1, f"the model's draft was rejected ({why}); the code-written memo is shown. Rejected draft: {text.strip()[:300]}"))
    except llm.ModelUnavailable as e:
        ws.x("INSERT INTO model_calls(at,purpose,ms,ok,accepted,tokens_in,tokens_out,note) VALUES(?,?,?,?,?,?,?,?)", (now(), "memo", round((time.perf_counter() - t0) * 1000), 0, 0, 0, 0, str(e)))
        ws.x("INSERT OR REPLACE INTO memos VALUES(?,?,?,?,?)", (cid, "template", tpl, 1, f"no model draft ({e}); written by code from the facts"))
    return detail(ws, cid)


class DecisionBody(BaseModel):
    outcome: str = Field(pattern="^(cleared|rejected)$")
    reason: str = Field(min_length=3)


@app.post("/api/v1/cases/{cid}/decision", tags=["review"])
def decide(cid: str, body: DecisionBody, ws: Workspace = Depends(workspace)) -> dict:
    case_row(ws, cid)
    res = ws.latest(cid)
    ws.set_analyst(cid, "decision", "final", {"outcome": body.outcome, "reason": body.reason, "code_said": res["outcome"], "at": now()})
    ws.audit(cid, "analyst", "case.decided", f"{body.outcome} (code said {res['outcome']}): {body.reason}")
    ws.deliver(cid, "case.decided", {"outcome": body.outcome, "code_outcome": res["outcome"]})
    return detail(ws, cid)


class WorkflowBody(BaseModel):
    tenant: str | None = None
    config: dict | None = None


@app.put("/api/v1/workflow", tags=["workflow"])
def set_workflow(body: WorkflowBody, ws: Workspace = Depends(workspace)) -> dict:
    if body.tenant:
        if body.tenant not in TENANTS:
            raise HTTPException(422, "unknown tenant")
        ws.tenant = body.tenant
    if body.config:
        cur = ws.cfg()
        for k, v in body.config.items():
            if k == "steps" and isinstance(v, dict):
                cur["steps"].update({s: bool(on) for s, on in v.items() if s in STEP_NAMES})
            elif k in cur and isinstance(v, int | float):
                cur[k] = float(v) if isinstance(cur[k], float) else int(v)
    return {"tenant": ws.tenant, "config": ws.configs}


@app.post("/api/v1/workflow/replay", tags=["workflow"], summary="Run every case again under the current workflow and report which decisions change")
def replay(ws: Workspace = Depends(workspace)) -> dict:
    changes = []
    t0 = time.perf_counter()
    for r in ws.q("SELECT id,name FROM cases ORDER BY rowid"):
        before = ws.latest(r["id"])
        after = ws.run_case(r["id"], "workflow replay")
        changes.append({"id": r["id"], "name": r["name"], "before": before["outcome"] if before else None, "before_tenant": before["tenant"] if before else None, "after": after["outcome"], "changed": (before or {}).get("outcome") != after["outcome"],
                        "reasons": [x["text"] for x in after["reasons"][:2]]})
    return {"tenant": ws.tenant, "changes": changes, "ms": round((time.perf_counter() - t0) * 1000, 1), "cases": [summary(ws, c["id"]) for c in changes]}


class ChaosBody(BaseModel):
    vendor: str = Field(pattern="^(registry|screening)$")
    mode: str = Field(pattern="^(ok|fail)$")


@app.post("/api/v1/chaos", tags=["operations"])
def chaos(body: ChaosBody, ws: Workspace = Depends(workspace)) -> dict:
    ws.chaos[body.vendor] = body.mode
    if body.mode == "ok":
        ws.breaker[body.vendor] = 0
    return {"chaos": ws.chaos}


class SinkBody(BaseModel):
    mode: str = Field(pattern="^(ok|flaky|down)$")


@app.post("/api/v1/webhooks/sink", tags=["webhooks"])
def sink(body: SinkBody, ws: Workspace = Depends(workspace)) -> dict:
    ws.sink_mode = body.mode
    return {"sink_mode": ws.sink_mode}


@app.get("/api/v1/webhooks", tags=["webhooks"])
def deliveries(ws: Workspace = Depends(workspace)) -> dict:
    rows = [dict(r) for r in ws.q("SELECT id,delivery,case_id,event,attempt,code,sig_ok,backoff_s,at,note,body FROM deliveries ORDER BY id DESC LIMIT 40")]
    groups: dict[str, dict] = {}
    for r in reversed(rows):
        g = groups.setdefault(r["delivery"], {"delivery": r["delivery"], "case_id": r["case_id"], "event": r["event"], "attempts": [], "body": r["body"]})
        g["attempts"].append({k: r[k] for k in ("attempt", "code", "sig_ok", "backoff_s", "at", "note")})
    out = list(groups.values())[::-1]
    for g in out:
        last = g["attempts"][-1]
        g["status"] = "delivered" if last["code"] == 200 else "rejected" if last["code"] < 500 else "dead-letter"
    return {"sink_mode": ws.sink_mode, "deliveries": out}


class TestHook(BaseModel):
    tamper: bool = False


@app.post("/api/v1/webhooks/test", tags=["webhooks"])
def test_hook(body: TestHook, ws: Workspace = Depends(workspace)) -> dict:
    return ws.deliver("webhook-test", "ping", {"hello": "synthetic"}, body.tamper)


@app.post("/api/v1/webhooks/{delivery}/redeliver", tags=["webhooks"])
def redeliver(delivery: str, ws: Workspace = Depends(workspace)) -> dict:
    r = ws.q("SELECT case_id,event,body FROM deliveries WHERE delivery=? ORDER BY id LIMIT 1", (delivery,))
    if not r:
        raise HTTPException(404, "no such delivery")
    return ws.deliver(r[0]["case_id"], r[0]["event"], json.loads(r[0]["body"])["data"])


def pct(vals: list[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    return round(s[min(len(s) - 1, int(round(p * (len(s) - 1))))], 1)


@app.get("/api/v1/metrics", tags=["operations"])
def metrics(ws: Workspace = Depends(workspace)) -> dict:
    q1 = "SELECT step, kind, ms, status FROM spans ORDER BY step, ms"
    t0 = time.perf_counter()
    rows = ws.q(q1)
    t1 = round((time.perf_counter() - t0) * 1000, 2)
    by: dict[tuple[str, str], list[float]] = {}
    fails: dict[str, int] = {}
    for r in rows:
        by.setdefault((r["step"], r["kind"]), []).append(r["ms"])
        if r["status"] not in ("ok", "pass", "review", "hold", "fail", "degraded"):
            fails[r["step"]] = fails.get(r["step"], 0) + 1
    steps = [{"step": k[0], "kind": k[1], "n": len(v), "p50": pct(v, 0.5), "p95": pct(v, 0.95), "max": round(max(v), 1)} for k, v in sorted(by.items())]
    q2 = "SELECT outcome, COUNT(*) AS n FROM runs WHERE id IN (SELECT MAX(id) FROM runs GROUP BY case_id) GROUP BY outcome"
    t0 = time.perf_counter()
    outcomes = {r["outcome"]: r["n"] for r in ws.q(q2)}
    t2 = round((time.perf_counter() - t0) * 1000, 2)
    q3 = "SELECT kind, COUNT(*) AS n FROM analyst GROUP BY kind"
    human = {r["kind"]: r["n"] for r in ws.q(q3)}
    q4 = "SELECT purpose, COUNT(*) AS calls, SUM(ok) AS ok, SUM(accepted) AS accepted, CAST(AVG(ms) AS INT) AS avg_ms FROM model_calls GROUP BY purpose"
    models = [dict(r) for r in ws.q(q4)]
    q5 = "SELECT COUNT(*) AS runs, SUM(ms) AS total_ms FROM spans"
    tot = dict(ws.q(q5)[0])
    return {"steps": steps, "outcomes": outcomes, "human_actions": human, "model_calls": models, "model_configured": llm.configured(), "span_totals": tot,
            "queries": [{"sql": q1, "ms": t1, "rows": len(rows)}, {"sql": q2, "ms": t2, "rows": len(outcomes)}, {"sql": q3, "ms": 0.0, "rows": len(human)}, {"sql": q4, "ms": 0.0, "rows": len(models)}],
            "breaker": ws.breaker, "chaos": ws.chaos, "recent_runs": [dict(r) for r in ws.q("SELECT id, case_id, tenant, outcome, at FROM runs ORDER BY id DESC LIMIT 8")]}


@app.post("/api/v1/eval/run", tags=["operations"], summary="Run the labelled extraction eval and its release gate")
def run_eval(ws: Workspace = Depends(workspace)) -> dict:
    return evalset.run_all()


STATIC = Path(os.environ.get("STATIC_DIR", Path(__file__).parent / "static"))


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    if path.startswith("api/"):
        return JSONResponse({"detail": "not found"}, status_code=404)
    f = (STATIC / path).resolve()
    if path and f.is_file() and STATIC.resolve() in f.parents:
        return FileResponse(f)
    idx = STATIC / "index.html"
    if idx.is_file():
        return FileResponse(idx)
    return JSONResponse({"detail": "web app not built; see /docs"}, status_code=404)
