"""FastAPI service. Identity comes from two demo headers; production would take it from the
SSO session (SAML/OIDC claims) and everything below the identity check stays the same."""

from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from coachtel import __version__, evalrun, llm, seed
from coachtel.rollup import rollup
from coachtel.skills import SKILLS, rule_extract
from coachtel.store import Conflict, Forbidden, NotFound, Platform

STATIC = Path(__file__).parent / "static"
plat = Platform()
app = FastAPI(title="ai-coaching-telemetry-platform", version=__version__)


def who(x_demo_role: str = Header(default=""), x_demo_user: str = Header(default="")) -> dict:
    if x_demo_role == "leader":
        return {"role": "leader", "uid": None}
    if x_demo_role == "user" and x_demo_user:
        try:
            plat.user(x_demo_user)
        except NotFound:
            raise HTTPException(401, "unknown user") from None
        return {"role": "user", "uid": x_demo_user}
    raise HTTPException(401, "send X-Demo-Role: user|leader (and X-Demo-User for a user)")


def user_only(me: dict = Depends(who)) -> dict:
    if me["role"] != "user":
        plat.log(
            f"{me['role']}:-", "denied", "user-endpoint", {"why": "leaders have no personal view"}
        )
        raise HTTPException(403, "this view belongs to individual users")
    return me


def leader_only(me: dict = Depends(who)) -> dict:
    if me["role"] != "leader":
        raise HTTPException(403, "leader view only")
    return me


def guarded(fn):
    try:
        return fn()
    except Forbidden as e:
        raise HTTPException(403, str(e)) from None
    except NotFound as e:
        raise HTTPException(404, str(e)) from None
    except Conflict as e:
        raise HTTPException(409, str(e)) from None


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway": bool(llm.GATEWAY)}


@app.get("/api/config")
def config():
    return {
        "people": [{"uid": p["uid"], "name": p["name"], "team": p["team"]} for p in seed.people()],
        "skills": SKILLS,
        "gateway": bool(llm.GATEWAY),
        "k": 3,
    }


@app.get("/api/me")
def me_view(me: dict = Depends(user_only)):
    u = plat.user(me["uid"])
    return {
        "uid": u["uid"],
        "name": u["name"],
        "team": u["team"],
        "shares_telemetry": plat.consent(u["uid"]),
        "sessions": plat.sessions_of(u["uid"]),
        "audit": plat.audit_for(f"user:{u['uid']}"),
    }


@app.get("/api/sessions/{sid}")
def session(sid: str, me: dict = Depends(who)):
    return guarded(lambda: plat.get_session(sid, me["uid"], me["role"]))


class Extract(BaseModel):
    mode: str = "rules"


@app.post("/api/sessions/{sid}/extract")
def extract(sid: str, body: Extract, request: Request, me: dict = Depends(user_only)):
    if body.mode not in ("rules", "model"):
        raise HTTPException(422, "mode must be rules or model")
    guarded(lambda: plat.get_session(sid, me["uid"], "user"))
    turns = plat.user_turns(sid)
    info = {
        "requested": body.mode,
        "tier": "offline rules",
        "label": "",
        "fallback_reason": None,
        "rejected": [],
        "sent_to_model": None,
    }
    if body.mode == "model":
        scrubbed = [llm.scrub(t, plat.names()) for t in turns]
        info["sent_to_model"] = scrubbed
        visitor = (request.headers.get("x-forwarded-for") or request.client.host or "").split(",")[
            0
        ]
        try:
            signals, rejected, tier, label = llm.model_extract(scrubbed, visitor.strip())
            info.update(tier=f"model ({tier})", label=label, rejected=rejected)
            source = "model"
        except llm.GatewayUnavailable as e:
            info["fallback_reason"] = str(e)
            signals, source = rule_extract(turns), "rules"
    else:
        signals, source = rule_extract(turns), "rules"
    guarded(lambda: plat.set_proposals(sid, me["uid"], signals, source, info["rejected"]))
    return {"extraction": info, "proposals": plat.proposals(sid)}


class Act(BaseModel):
    level: int | None = None


@app.post("/api/signals/{pid}/{action}")
def act(pid: int, action: str, body: Act | None = None, me: dict = Depends(user_only)):
    if action not in ("accept", "reject", "undo", "edit"):
        raise HTTPException(404, "unknown action")
    return guarded(
        lambda: {"proposals": plat.act(pid, me["uid"], action, body.level if body else None)}
    )


class Consent(BaseModel):
    shared: bool


@app.put("/api/me/consent")
def consent(body: Consent, me: dict = Depends(user_only)):
    plat.set_consent(me["uid"], body.shared)
    return {"shares_telemetry": plat.consent(me["uid"])}


@app.get("/api/rollup")
def rollup_view(_: dict = Depends(leader_only), user: str | None = None):
    if user is not None:
        raise HTTPException(422, "roll-ups cannot be filtered by person")
    return rollup(plat.telemetry)


@app.get("/api/audit/summary")
def audit_summary(_: dict = Depends(leader_only)):
    return {"actions": plat.audit_counts()}


@app.get("/api/eval")
def eval_view(_: dict = Depends(who)):
    rl = rollup(plat.telemetry)
    return {
        "extractor": evalrun.extractor_eval(),
        "validity": evalrun.validity_eval(rl),
        "privacy": evalrun.privacy_invariants(plat),
    }


@app.post("/api/eval/model")
def eval_model(request: Request, _: dict = Depends(who)):
    visitor = (request.headers.get("x-forwarded-for") or request.client.host or "").split(",")[0]
    return evalrun.model_eval(plat, visitor.strip())


@app.post("/api/reset")
def reset(_: dict = Depends(who)):
    plat.reset()
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
