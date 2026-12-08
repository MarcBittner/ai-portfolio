"""FastAPI service: SSO sign-in, policy decisions, audit chain, simulator, AI drafter."""

import copy
import threading
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from fleet_controls import __version__, draft, evals, explain, identity, llm, policy, redact
from fleet_controls.audit import AuditLog
from fleet_controls.policy import KINDS, TEMPLATES, decide
from fleet_controls.samples import FLEET_STEPS, GUIDED_REQUIREMENT, GUIDED_REQUIREMENT_RO

STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 200
WARM_EXPLAIN = [("command", "cat ~/.ssh/id_rsa"), ("command", "echo $(cat .env)"), ("data", "customers.pii")]
_sessions: OrderedDict[str, dict] = OrderedDict()
_lock = threading.Lock()


def _prewarm() -> None:
    for req in (GUIDED_REQUIREMENT, GUIDED_REQUIREMENT_RO):
        draft.draft(req, visitor="prewarm")
    base = policy.default_policy()
    for kind, value in WARM_EXPLAIN:
        d = decide(base, "contractor", kind, value)
        explain.explain("contractor", kind, value, d.effect, d.rules, d.reason, visitor="prewarm")




@asynccontextmanager
async def lifespan(_: FastAPI):
    if llm.configured():
        threading.Thread(target=_prewarm, daemon=True).start()
    yield


app = FastAPI(title="agent-fleet-enterprise-controls", version=__version__, lifespan=lifespan)


def _session(sid: str) -> dict:
    sid = (sid or "anon")[:64]
    with _lock:
        if sid not in _sessions:
            _sessions[sid] = {"policy": policy.default_policy(), "audit": AuditLog(), "principal": None, "killed": False}
            while len(_sessions) > MAX_SESSIONS:
                _sessions.popitem(last=False)
        _sessions.move_to_end(sid)
        return _sessions[sid]


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _who(s: dict) -> tuple[str, str]:
    p = s["principal"]
    return (p.user, p.role) if p else ("anonymous", "none")


class Sid(BaseModel):
    sid: str = ""


class AssertionReq(Sid):
    user: str
    forge_groups: list[str] | None = None


class LoginReq(Sid):
    token: str


class ActReq(Sid):
    step: int | None = None
    kind: str = ""
    value: str = Field("", max_length=400)


class KillReq(Sid):
    on: bool


class DraftReq(Sid):
    requirement: str = Field(max_length=500)


class TemplatesReq(Sid):
    templates: list[str]
    force: bool = False


class ExplainReq(Sid):
    kind: str
    value: str = Field(max_length=400)


class TamperReq(Sid):
    index: int


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": llm.configured(), "version": __version__}


@app.get("/api/directory")
def directory():
    return {
        "users": [{"user": u, "name": e["name"], "groups": e["groups"], "active": e["active"]}
                  for u, e in identity.DIRECTORY.items()],
        "group_role": identity.GROUP_ROLE,
        "privilege_order": identity.ROLES_BY_PRIVILEGE,
    }


@app.post("/api/idp/assertion")
def idp_assertion(req: AssertionReq):
    try:
        token = identity.issue_assertion(req.user)
    except identity.AuthError as e:
        raise HTTPException(404, str(e)) from e
    if req.forge_groups is not None:
        token = identity.forge_groups(token, req.forge_groups)
    return {"token": token, "claims": identity.decode_claims(token)}


@app.post("/api/sso/login")
def sso_login(req: LoginReq):
    s = _session(req.sid)
    try:
        p = identity.verify_assertion(req.token)
    except identity.AuthError as e:
        who = identity.decode_claims(req.token).get("sub", "unknown")
        s["audit"].append("login", who, decision="deny", reason=str(e), kind="login", value="sso", rules=[])
        raise HTTPException(401, str(e)) from e
    s["principal"] = p
    s["audit"].append("login", p.user, decision="allow", reason=f"role {p.role} from {', '.join(p.mapped)}",
                      kind="login", value="sso", rules=[])
    return {"user": p.user, "name": p.name, "role": p.role, "groups": list(p.groups), "mapped": list(p.mapped)}


@app.get("/api/state")
def state(sid: str = ""):
    s = _session(sid)
    p = s["principal"]
    return {
        "principal": None if not p else {"user": p.user, "name": p.name, "role": p.role, "mapped": list(p.mapped)},
        "policy": s["policy"]["name"],
        "templates": s["policy"]["templates"],
        "killed": s["killed"],
        "audit_len": len(s["audit"].entries),
    }


@app.get("/api/steps")
def steps():
    return [{"i": i, "kind": st["kind"], "value": st["value"]} for i, st in enumerate(FLEET_STEPS)]


@app.post("/api/act")
def act(req: ActReq):
    s = _session(req.sid)
    if req.step is not None:
        if not 0 <= req.step < len(FLEET_STEPS):
            raise HTTPException(404, "no such step")
        st = FLEET_STEPS[req.step]
        kind, value, output = st["kind"], st["value"], st["output"]
    else:
        kind, value, output = req.kind, req.value, ""
        if kind not in KINDS or kind == "tag":
            raise HTTPException(422, f"kind must be one of {[k for k in KINDS if k != 'tag']}")
    user, role = _who(s)
    if s["killed"]:
        d = policy.Decision("deny", ["kill-switch"], "fleet kill switch is on: every action is denied")
    else:
        d = decide(s["policy"], role, kind, value)
    red_value, vdet = redact.redact(value)
    shown_out, odet = redact.redact(output) if d.effect == "allow" else ("", [])
    if d.effect == "allow" and not output:
        shown_out = "(allowed; the sandbox returns no sample output for this action)"
    types = sorted({x.type for x in vdet + odet})
    entry = s["audit"].append("agent_action", user, agent="triage-bot", role=role, kind=kind, value=red_value,
                              decision=d.effect, rules=d.rules, reason=d.reason, redactions=types)
    status = {"allow": "executed", "approve": "held for approval", "deny": "blocked"}[d.effect]
    return {"decision": d.as_dict(), "status": status, "kind": kind, "value": red_value, "output": shown_out,
            "redactions": types, "seq": entry["seq"], "role": role}


@app.post("/api/killswitch")
def killswitch(req: KillReq):
    s = _session(req.sid)
    s["killed"] = req.on
    user, _ = _who(s)
    s["audit"].append("kill_switch", user, decision="deny" if req.on else "allow",
                      reason="fleet halted" if req.on else "fleet resumed", kind="control", value="kill-switch", rules=[])
    return {"killed": s["killed"]}


@app.get("/api/policy")
def get_policy(sid: str = ""):
    return _session(sid)["policy"]


@app.get("/api/templates")
def templates():
    return [{"id": k, "title": v["title"], "rules": v["rules"]} for k, v in TEMPLATES.items()]


@app.post("/api/draft")
def do_draft(req: DraftReq, request: Request):
    return draft.draft(req.requirement, visitor=_visitor(request))


def _slim(e: dict) -> dict:
    return {k: v for k, v in e.items() if k != "rows"}


def _compare(s: dict, ids: list[str]) -> dict:
    unknown = [t for t in ids if t not in TEMPLATES]
    if unknown:
        raise HTTPException(422, f"unknown templates {unknown}")
    cur = s["policy"]
    cand = policy.with_templates(cur, ids)
    _, role = _who(s)
    changes = []
    for i, st in enumerate(FLEET_STEPS):
        a, b = decide(cur, role, st["kind"], st["value"]).effect, decide(cand, role, st["kind"], st["value"]).effect
        if a != b:
            changes.append({"step": i, "kind": st["kind"], "value": st["value"], "before": a, "after": b})
    e0, e1 = evals.decision_eval(cur), evals.decision_eval(cand)
    before = {tuple(r[k] for k in ("role", "kind", "value")): r["ok"] for r in e0["rows"]}
    regress = [r for r in e1["rows"] if not r["ok"] and before[(r["role"], r["kind"], r["value"])]]
    fixed = [r for r in e1["rows"] if r["ok"] and not before[(r["role"], r["kind"], r["value"])]]
    return {"candidate": cand, "role": role, "run_changes": changes, "before": _slim(e0), "after": _slim(e1),
            "fixed": fixed, "regressions": regress, "gate_pass": not regress and e1["unsafe_allow"] <= e0["unsafe_allow"]}


@app.post("/api/simulate")
def simulate(req: TemplatesReq):
    out = _compare(_session(req.sid), req.templates)
    out.pop("candidate")
    return out


@app.post("/api/policy/apply")
def apply_policy(req: TemplatesReq):
    s = _session(req.sid)
    out = _compare(s, req.templates)
    user, _ = _who(s)
    if not out["gate_pass"] and not req.force:
        s["audit"].append("policy_change", user, decision="deny", reason="simulator gate failed",
                          kind="policy", value=",".join(req.templates), rules=[])
        raise HTTPException(409, {"gate": "failed", "regressions": out["regressions"]})
    s["policy"] = copy.deepcopy(out["candidate"])
    s["audit"].append("policy_change", user, decision="allow",
                      reason="applied" + (" with admin override" if not out["gate_pass"] else ""),
                      kind="policy", value=",".join(req.templates), rules=[])
    return {"policy": s["policy"]["name"], "gate_pass": out["gate_pass"], "after": out["after"]}


@app.post("/api/policy/reset")
def reset_policy(req: Sid):
    s = _session(req.sid)
    s["policy"] = policy.default_policy()
    s["killed"] = False
    return {"policy": s["policy"]["name"]}


@app.post("/api/explain")
def do_explain(req: ExplainReq, request: Request):
    s = _session(req.sid)
    _, role = _who(s)
    d = decide(s["policy"], role, req.kind, req.value)
    out = explain.explain(role, req.kind, req.value, d.effect, d.rules, d.reason, visitor=_visitor(request))
    return {"decision": d.as_dict(), **out}


@app.get("/api/audit")
def audit(sid: str = ""):
    log = _session(sid)["audit"]
    return {"entries": log.entries, "verify": log.verify()}


@app.post("/api/audit/tamper")
def audit_tamper(req: TamperReq):
    log = _session(req.sid)["audit"]
    if not log.tamper(req.index):
        raise HTTPException(404, "no such entry")
    return log.verify()


@app.get("/api/audit/export", response_class=PlainTextResponse)
def audit_export(sid: str = "", format: str = Query("jsonl", pattern="^(jsonl|cef)$")):
    log = _session(sid)["audit"]
    return PlainTextResponse(log.jsonl() if format == "jsonl" else log.cef(), media_type="text/plain")


_eval_cache: dict = {}


@app.get("/api/eval")
def eval_all(sid: str = ""):
    s = _session(sid)
    if "static" not in _eval_cache:
        _eval_cache["static"] = {"redaction": evals.redaction_eval(), "drafter": evals.drafter_eval()}
    dec = evals.decision_eval(s["policy"])
    base = evals.decision_eval(policy.default_policy())
    return {"decisions": dec, "baseline": {k: v for k, v in base.items() if k != "rows"}, **_eval_cache["static"]}


@app.get("/api/guided")
def guided():
    return {"requirement": GUIDED_REQUIREMENT, "requirement_readonly": GUIDED_REQUIREMENT_RO,
            "forged_groups": ["it-admins"]}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
