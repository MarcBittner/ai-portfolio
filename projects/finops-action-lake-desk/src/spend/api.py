from __future__ import annotations

import re
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import ai, auth, data, devflow, engine, lake, llm

app = FastAPI(title="FinOps action desk")
store = engine.Store()
STATIC = Path(__file__).parent / "static"


def visitor(request: Request) -> str:
    return request.headers.get("x-visitor-id", "")


class TokenIn(BaseModel):
    role: str


class BudgetIn(BaseModel):
    amount: float


class AssignIn(BaseModel):
    assignee: str


class ResolveIn(BaseModel):
    cause: str
    note: str = ""


class RecIn(BaseModel):
    status: str
    realized: float | None = None


class IngestIn(BaseModel):
    rows: list[dict]


class ReviewIn(BaseModel):
    team: str
    diff: str


class ChangeIn(BaseModel):
    team: str
    resources: list[dict]


@app.get("/health")
def health():
    return {"ok": True, "gateway": llm.configured()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/auth/token")
def token(body: TokenIn):
    try:
        user = "finance.analyst" if body.role == "finance" else "ana.kovacs"
        return {"token": auth.issue(body.role, user), "role": body.role, "user": user}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/reset")
def reset():
    store.reset()
    return {"ok": True}


@app.get("/api/summary")
def summary():
    return {"budgets": engine.budget_status(store), "savings": engine.savings_summary(store), "as_of": data.END.isoformat(), "rows": len(store.rows)}


@app.get("/api/anomalies")
def anomalies():
    return engine.with_state(store)


@app.get("/api/recommendations")
def recommendations():
    return list(store.recs.values())


@app.get("/api/log")
def log():
    return store.log[-30:]


@app.put("/api/budgets/{team}")
def set_budget(team: str, body: BudgetIn, who: dict = Depends(auth.finance)):
    if team not in store.budgets:
        raise HTTPException(404, "unknown team")
    if body.amount <= 0:
        raise HTTPException(422, "budget must be positive")
    store.budgets[team] = body.amount
    store.event(who["user"], f"set {team} budget to ${body.amount:,.0f}")
    return {"team": team, "budget": body.amount}


@app.post("/api/ingest")
def ingest(body: IngestIn, who: str = Depends(auth.service)):
    ok, bad = [], []
    for i, row in enumerate(body.rows):
        err = data.validate_row(row)
        (bad.append({"row": i, "reason": err}) if err else ok.append(row))
    store.rows.extend(ok)
    store.event(who, f"ingested {len(ok)} rows, rejected {len(bad)}")
    return {"accepted": len(ok), "rejected": bad}


@app.post("/api/anomalies/{aid}/assign")
def assign(aid: str, body: AssignIn, who: dict = Depends(auth.person)):
    try:
        r = engine.advance_followup(store, aid, "assigned", assignee=body.assignee)
    except KeyError as exc:
        raise HTTPException(404, "unknown anomaly") from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    store.event(who["user"], f"assigned {aid} to {body.assignee}")
    return r


@app.post("/api/anomalies/{aid}/explain")
def explain(aid: str, request: Request):
    a = next((x for x in engine.with_state(store) if x["id"] == aid), None)
    if not a:
        raise HTTPException(404, "unknown anomaly")
    out = ai.explain(a, visitor(request))
    if a["status"] == "assigned":
        engine.advance_followup(store, aid, "explained", note=out["text"])
    return out


@app.post("/api/anomalies/{aid}/resolve")
def resolve(aid: str, body: ResolveIn, who: dict = Depends(auth.person)):
    try:
        r = engine.advance_followup(store, aid, "resolved", cause=body.cause, note=body.note)
    except KeyError as exc:
        raise HTTPException(404, "unknown anomaly") from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    store.event(who["user"], f"resolved {aid}: {body.cause}")
    return r


@app.post("/api/anomalies/{aid}/agent")
def agent(aid: str, request: Request, who: dict = Depends(auth.person)):
    a = next((x for x in engine.with_state(store) if x["id"] == aid), None)
    if not a:
        raise HTTPException(404, "unknown anomaly")
    out = ai.propose(a, store.recs, data.TEAMS, visitor(request))
    pid = f"P{len(store.proposals) + 1}"
    store.proposals[pid] = {"id": pid, "anomaly": aid, "state": "pending", **out["proposal"]}
    store.event("agent", f"proposed {out['proposal']['tool']} for {aid} ({out['source']})")
    return {**out, "id": pid}


@app.post("/api/proposals/{pid}/{decision}")
def decide(pid: str, decision: str, who: dict = Depends(auth.person)):
    p = store.proposals.get(pid)
    if not p:
        raise HTTPException(404, "unknown proposal")
    if decision not in ("approve", "reject"):
        raise HTTPException(404, "unknown decision")
    if p["state"] != "pending":
        raise HTTPException(409, "already decided")
    p["state"] = "approved" if decision == "approve" else "rejected"
    if decision == "approve":
        args = p["args"]
        try:
            if p["tool"] == "open_followup":
                engine.advance_followup(store, p["anomaly"], "assigned", assignee=args["assignee"])
            elif p["tool"] == "propose_optimization":
                rec = store.recs[args["rec_id"]]
                if rec["status"] == "proposed":
                    engine.advance_rec(store, rec["id"], "accepted")
            elif p["tool"] == "tighten_alert":
                store.event(who["user"], f"alert for {args['team']} set to {args['threshold_pct']} percent")
        except ValueError as exc:
            p["state"] = "pending"
            raise HTTPException(409, str(exc)) from exc
    store.event(who["user"], f"{p['state']} proposal {pid}")
    return p


@app.post("/api/recommendations/{rid}")
def move_rec(rid: str, body: RecIn, who: dict = Depends(auth.person)):
    if rid not in store.recs:
        raise HTTPException(404, "unknown recommendation")
    try:
        r = engine.advance_rec(store, rid, body.status, body.realized)
    except (ValueError, KeyError) as exc:
        raise HTTPException(409, str(exc)) from exc
    store.event(who["user"], f"{rid} -> {body.status}")
    return r


@app.post("/api/change-check")
def change_check(body: ChangeIn, request: Request):
    try:
        res = engine.change_check(store, body.team, body.resources)
    except KeyError as exc:
        raise HTTPException(404, "unknown team") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    fallback = (f"This change adds ${res['monthly_delta']:,.0f} a month against {'-' if res['headroom'] < 0 else ''}${abs(res['headroom']):,.0f} of forecast headroom: {res['verdict']}.")
    try:
        r = llm.chat(ai.SYSTEM, f"Pull request cost check. Monthly delta ${res['monthly_delta']:,.0f}, headroom {'-' if res['headroom'] < 0 else ''}${abs(res['headroom']):,.0f}, verdict {res['verdict']}. Write a two-sentence review comment.", visitor(request), 80)
        known = {f"{res['monthly_delta']:,.0f}", f"{abs(res['headroom']):,.0f}"}
        ok = all(n.replace(",", "").split(".")[0] in {k.replace(",", "") for k in known} for n in re.findall(r"\$\s?([\d,]+(?:\.\d+)?)", r["text"]))
        comment = {"text": r["text"].strip(), "source": "model", "tier": r["tier"], "label": r["label"]} if ok else {"text": fallback, "source": "rule-based", "note": "model cited other figures; replaced"}
    except llm.GatewayUnavailable as exc:
        comment = {"text": fallback, "source": "rule-based", "note": f"model unavailable: {exc}"}
    return {**res, "comment": comment}


@app.get("/api/lake")
def lake_report():
    return {**lake.slo_report(store), "recent": lake.partitions(store)[-7:]}


@app.post("/api/pr-review")
def pr_review(body: ReviewIn, request: Request):
    try:
        return devflow.review(store, body.team, body.diff, visitor(request))
    except KeyError as exc:
        raise HTTPException(404, "unknown team") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
