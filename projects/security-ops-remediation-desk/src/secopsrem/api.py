import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from secopsrem import __version__, actions, evaluate, fleet, model, policy, remediation, store, triage

HERE = Path(__file__).parent
app = FastAPI(title="security-ops-remediation-desk", version=__version__)
_eval_cache: dict = {}
SEED = 7


class ExplainIn(BaseModel):
    use_model: bool = True
    simulate_bad: bool = False


class ProposeIn(BaseModel):
    isolate: bool = False


class Decision(BaseModel):
    approve: bool


class DraftIn(BaseModel):
    text: str = Field("", max_length=300)
    use_model: bool = True


class PolicyIn(BaseModel):
    policy: dict


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


def _case(cid: str) -> dict:
    c = next((x for x in triage.cases(fleet.get(SEED)) if x["id"] == cid), None)
    if not c:
        raise HTTPException(404, "no such case")
    return c


def _result(res: tuple[dict | None, str]) -> dict:
    p, err = res
    if p is None:
        raise HTTPException(404 if err.startswith("unknown") else 409, err)
    return p


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/api/overview")
def overview() -> dict:
    fl = fleet.get(SEED)
    cs = triage.cases(fl)
    by = {}
    for c in cs:
        by[c["verdict"]] = by.get(c["verdict"], 0) + 1
    return {"devices": len(fl.devices), "alerts": len(fl.alerts), "cases": len(cs), "by_verdict": by,
            "vendor_high_or_medium": sum(a["vendor_severity"] in ("high", "medium") for a in fl.alerts),
            "isolated": sorted(store.ISOLATED), "isolation_budget": store.ISOLATION_BUDGET, "samples": policy.SAMPLES}


@app.get("/api/cases")
def cases() -> list[dict]:
    return [triage.public(c) for c in triage.cases(fleet.get(SEED))]


@app.post("/api/cases/{cid}/explain")
def explain(cid: str, body: ExplainIn, request: Request) -> dict:
    c = _case(cid)
    store.bump("explains")
    if body.use_model and not body.simulate_bad:
        store.bump("model_calls")
    return triage.explain(c, body.use_model, body.simulate_bad, _visitor(request))


@app.get("/api/cases/{cid}/truth")
def truth(cid: str) -> dict:
    c = _case(cid)
    return {"labels": c["labels"], "kinds": c["kinds"]}


@app.post("/api/cases/{cid}/propose")
def propose(cid: str, body: ProposeIn) -> dict:
    p, err = actions.propose(_case(cid), body.isolate)
    if p is None:
        raise HTTPException(409, err)
    return p


@app.post("/api/proposals/{pid}/decide")
def decide(pid: str, body: Decision) -> dict:
    return _result(actions.decide(pid, body.approve))


@app.post("/api/proposals/{pid}/apply")
def apply(pid: str) -> dict:
    return _result(actions.apply(pid))


@app.post("/api/devices/{did}/release")
def release(did: str) -> dict:
    return {"released": actions.release(did)}


@app.post("/api/policy/draft")
def policy_draft(body: DraftIn, request: Request) -> dict:
    store.bump("policy_drafts")
    r = policy.draft(body.text, body.use_model, _visitor(request), fleet.get(SEED))
    r["violations"] = policy.guards(r["policy"], fleet.get(SEED))
    return r


@app.post("/api/policy/check")
def policy_check(body: PolicyIn) -> dict:
    fl = fleet.get(SEED)
    v = policy.guards(body.policy, fl)
    return {"violations": v, "dry_run": policy.dry_run(body.policy, fl) if not policy.validate(body.policy) else None}


@app.post("/api/policy/rollout")
def policy_rollout(body: PolicyIn) -> dict:
    fl = fleet.get(SEED)
    v = policy.guards(body.policy, fl)
    if v:
        store.bump("refused")
        store.audit("policy_refused", name=str(body.policy.get("name")), why=v[0])
        return {"violations": v}
    r = policy.rollout(body.policy, fl)
    store.bump("rollouts")
    if r["status"] == "rolled_back":
        store.bump("rollbacks")
    store.audit("rollout", name=body.policy["name"], status=r["status"], halted_at=r["halted_at"] or "-")
    return {"violations": [], **r}


def _ticket(res: tuple[dict | None, str]) -> dict:
    t, err = res
    if t is None:
        raise HTTPException(404 if err.startswith("unknown") else 409, err)
    return t


@app.get("/api/tickets")
def tickets() -> list[dict]:
    return list(store.TICKETS.values())


@app.post("/api/cases/{cid}/ticket")
def open_ticket(cid: str) -> dict:
    return _ticket(remediation.open_for(_case(cid)))


@app.post("/api/tickets/{tid}/steps/{n}/done")
def step_done(tid: str, n: int) -> dict:
    return _ticket(remediation.complete_step(tid, n))


@app.post("/api/tickets/{tid}/lesson")
def lesson(tid: str) -> dict:
    return _ticket(remediation.file_lesson(tid))


@app.post("/api/tickets/{tid}/close")
def close_ticket(tid: str) -> dict:
    return _ticket(remediation.close(tid))


@app.post("/api/reset")
def reset() -> dict:
    store.reset()
    return {"ok": True}


@app.get("/api/audit")
def audit() -> list[dict]:
    return list(store.AUDIT)[:40]


@app.get("/api/eval")
def eval_() -> dict:
    if "r" not in _eval_cache:
        _eval_cache["r"] = evaluate.run()
    return _eval_cache["r"]


@app.get("/api/ops")
def ops() -> dict:
    return {"version": __version__, "uptime_s": int(time.time() - store.STARTED), "gateway_configured": bool(model.gateway_url()),
            "counters": store.COUNTERS}


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(HERE / "static" / "index.html")
