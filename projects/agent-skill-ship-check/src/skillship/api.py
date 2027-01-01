"""The one API. The OpenAPI page and agents.txt are both made from what is declared here."""

import os
import secrets
import time
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

import jwt
from fastapi import FastAPI, Form
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import authority as au
from . import evaluate, night, recover, skill
from .agent import base_files

STATIC = Path(__file__).parent / "static"
KEY = os.urandom(32)
EXCHANGE = "urn:ietf:params:oauth:grant-type:token-exchange"
JWT_TYPE = "urn:ietf:params:oauth:token-type:jwt"

ABOUT = """Agents act for a person. Every call to /api/act carries a signed token and a proof.

The token names the person (sub) and the chain of agents (act), as in RFC 8693. It ends after one hour.
The proof is the HMAC-SHA256, in hex, of "token|right|target" with the agent's secret.
A refusal is an error body with what was missing, who may give it and next_call, the one call to make.
Everything here is made up. There is no sign-in: anyone may answer as any made-up person."""

app = FastAPI(title="Agent authority and skill check", description=ABOUT, version="1", redoc_url=None)
app.add_middleware(GZipMiddleware, minimum_size=2000)


class Take(BaseModel):
    model_config = ConfigDict(extra="forbid")
    person: Literal["release-lead", "billing-dev", "support-dev"]
    right: Literal["files:read", "files:write", "tests:run", "branch:push", "deps:add", "secrets:read",
                   "release:publish"]


Rule = Literal["read_tests", "run_checks", "shared", "read_all", "skip", "small"]


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rules: list[Rule] | None = Field(None, max_length=6, description="rules of the edited skill; omit for the first sample")
    take: Take | None = Field(None, description="one right to take from one person before the night")


class Recover(BaseModel):
    model_config = ConfigDict(extra="forbid")
    take: Take | None = Field(None, description="as for /api/run")
    action: int = Field(ge=0, le=5000, description="number of a refused action of the night")


class Act(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(max_length=4000, description="your delegated token")
    proof: str = Field(max_length=128, description="HMAC-SHA256 of token|right|target with your secret")
    right: str = Field(max_length=40, description="the right the call needs, such as files:write")
    target: str = Field(max_length=200, description="the file, branch or package")


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(max_length=4000, description="the token that was refused")
    right: str = Field(max_length=40, description="the missing right")


class Approve(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ask: str = Field(max_length=4000, description="the ask value from /api/asks")
    approver: str = Field(max_length=40, description="the person who was asked")


def held_without(take):
    held = dict(night.HELD)
    if take:
        held[take.person] = held[take.person] - {take.right}
    return held


def bad(status, error, description):
    return JSONResponse({"error": error, "error_description": description}, status)


@lru_cache(maxsize=32)
def night_run(person="", right=""):
    held = dict(night.HELD)
    if person:
        held[person] = held[person] - {right}
    guard = au.Guard(KEY, held)
    return guard, *night.run(guard)


def night_view(take):
    guard, actions, issued, _ = night_run(*((take.person, take.right) if take else ("", "")))
    before = night_run()[1]
    stood = {(a["request"], a["agent"], a["right"], a["target"], a["at"]) for a in before if a["ok"]}
    limits, rows = [""], []
    newly = 0
    for a in actions:
        if a["limit"] not in limits:
            limits.append(a["limit"])
        new = not a["ok"] and (a["request"], a["agent"], a["right"], a["target"], a["at"]) in stood
        newly += new
        rows.append([night.clock(a["at"]), a["request"], a["agent"], a["right"], a["target"], a["code"],
                     limits.index(a["limit"]), issued[a["token"]], int(new)])
    tokens = []
    for token in issued:
        try:
            claims = guard.read(token)
        except jwt.InvalidTokenError:
            payload = jwt.decode(token, options={"verify_signature": False})
            tokens.append({**_shown(payload), "signature": "does not match"})
            continue
        tokens.append(_shown(claims))
    return {
        "requests": [{"id": r.id, "person": r.person, "agent": r.agent, "sub_agent": r.sub[0] if r.sub else None,
                      "at": night.clock(r.at), "allowed": list(r.allowed), "ask": r.ask} for r in night.REQUESTS],
        "held": {p: au.ordered(rights) for p, rights in guard.held.items()},
        "actions": rows, "limits": limits, "tokens": tokens,
        "allowed": sum(a["ok"] for a in actions), "stopped": sum(not a["ok"] for a in actions), "newly": newly,
    }


def _shown(claims):
    shown = {k: claims[k] for k in ("sub", "act", "scope") if k in claims}
    return {**shown, "exp": night.clock(claims["exp"])}


@app.get("/health")
def health():
    """Answers 200 when the app is up."""
    return {"ok": True}


@app.post("/api/run")
def run(settings: Settings):
    """Run the 60 past tasks under the current and the edited skill, and replay the night."""
    rules = settings.rules if settings.rules is not None else skill.load(next(iter(skill.SAMPLES)))
    return {
        "skill": evaluate.report(tuple(rules)),
        "chosen": list(rules),
        "night": night_view(settings.take),
        "names": {"rights": au.RIGHTS, "people": au.PEOPLE, "agents": au.AGENTS},
        "rules": skill.RULES,
        "samples": {name: {"title": title, "rules": skill.load(name)} for name, title in skill.SAMPLES.items()},
        "current": skill.load("current"),
        "model": "live" if os.environ.get("LLM_GATEWAY_URL") else "none",
    }


@app.get("/api/sample")
def sample():
    """Tokens for trying the API as the fixer, sent by the billing developer, who did not allow a push."""
    guard = au.Guard(KEY, dict(night.HELD))
    now = time.time()
    request = guard.person_token("billing-dev", ("files:read", "files:write", "tests:run"), "sample", now)
    actor = guard.actor_token("fixer", now)
    return {"request_token": request, "actor_token": actor, "agent_secret": guard.secret("fixer").hex(),
            "token": guard.exchange(request, actor, None, now)}


@app.post("/api/act", responses={403: {"description": "Refused, with next_call"}})
def act(call: Act):
    """Try one action. The guard checks signature, chain, agent, end time and rights."""
    if call.right not in au.RIGHTS:
        return bad(422, "unknown_right", "No such right. The rights are: " + ", ".join(au.RIGHTS) + ".")
    decision = au.Guard(KEY, dict(night.HELD)).check(call.token, call.proof, call.right, call.target, time.time())
    if not decision.ok:
        return JSONResponse(decision.refusal, 403)
    result = {"ok": True}
    if call.right == "files:read" and call.target in base_files():
        result["content"] = base_files()[call.target]
    return result


@app.post("/api/token", responses={400: {"description": "RFC 8693 error"}})
def token(
    grant_type: Annotated[str, Form(max_length=100, description=EXCHANGE)],
    subject_token: Annotated[str, Form(max_length=4000, description="the token yours is made from")],
    subject_token_type: Annotated[str, Form(max_length=100, description=JWT_TYPE)],
    actor_token: Annotated[str, Form(max_length=4000, description="your own actor token")],
    actor_token_type: Annotated[str, Form(max_length=100, description=JWT_TYPE)],
    scope: Annotated[str | None, Form(max_length=300, description="fewer rights than subject_token has")] = None,
):
    """Token exchange (RFC 8693): swap the token above you and your actor token for your own token."""
    if grant_type != EXCHANGE or {subject_token_type, actor_token_type} != {JWT_TYPE}:
        return bad(400, "invalid_request", f"grant_type is {EXCHANGE} and both token types are {JWT_TYPE}.")
    guard, now = au.Guard(KEY, dict(night.HELD)), time.time()
    try:
        made = guard.exchange(subject_token, actor_token, scope.split() if scope is not None else None, now)
    except au.Denied as denied:
        return JSONResponse(denied.body, 400)
    claims = guard.read(made)
    return {"access_token": made, "issued_token_type": JWT_TYPE, "token_type": "N_A",
            "expires_in": int(claims["exp"] - now), "scope": claims["scope"]}


def file_ask(guard, refused_token, right):
    claims = guard.read(refused_token)
    if right not in au.RIGHTS or claims.get("use") == "actor":
        raise ValueError
    person = claims["sub"]
    asked = person if right in guard.held[person] else "release-lead"
    slip = jwt.encode({"use": "ask", "person": person, "asked": asked, "right": right, "req": claims["req"],
                       "allowed": claims["allowed"], "n": secrets.token_hex(4)}, KEY, algorithm="HS256")
    return {"status": "waiting", "asked": asked, "right": right, "ask": slip,
            "approve_with": {"method": "POST", "path": "/api/asks/approve",
                             "body": {"ask": "$ask", "approver": asked}},
            "hint": "Go on with work that does not need this right."}


@app.post("/api/asks", status_code=202, responses={409: {"description": "Not a token or right of ours"}})
def asks(body: Ask):
    """Ask the person for one missing right."""
    try:
        return file_ask(au.Guard(KEY, dict(night.HELD)), body.token, body.right)
    except (jwt.InvalidTokenError, ValueError, KeyError):
        return bad(409, "cannot_ask", "Send a token this service signed and a right it knows.")


@app.post("/api/asks/approve", responses={409: {"description": "Cannot be approved"}})
def approve(body: Approve):
    """The person answers yes: a new request token with that one right added."""
    try:
        slip = jwt.decode(body.ask, KEY, algorithms=["HS256"])
        if slip.get("use") != "ask":
            raise ValueError
    except (jwt.InvalidTokenError, ValueError):
        return bad(409, "unknown_ask", "This is not an ask this service made.")
    if body.approver != slip["asked"]:
        return bad(409, "wrong_person", f"The {au.PEOPLE[slip['asked']]} was asked, nobody else can say yes.")
    guard = au.Guard(KEY, dict(night.HELD))
    if slip["right"] not in guard.held[slip["person"]]:
        return bad(409, "not_held", "That person does not hold this right, so it cannot be put on their request.")
    allowed = set(slip["allowed"]) | {slip["right"]}
    return {"status": "approved", "request_token": guard.person_token(slip["person"], allowed, slip["req"],
                                                                      time.time())}


@app.post("/api/recover", responses={409: {"description": "That action was not refused"}})
def recovery(body: Recover):
    """Give a refusal of the night to a model (live or recorded), check its call, make it and report."""
    guard, actions, _, request_tokens = night_run(*((body.take.person, body.take.right) if body.take else ("", "")))
    if body.action >= len(actions) or actions[body.action]["ok"]:
        return bad(409, "not_refused", "Pick a stopped action.")
    refused = actions[body.action]
    ran, call, note = recover.choose(refused["refusal"])
    agent, at = refused["agent"], refused["at"]
    if call["path"] == "/api/asks":
        answer = file_ask(guard, refused["token"], refused["right"])
        said = (f"The {au.PEOPLE[answer['asked']]} now has the ask. "
                f"The {au.AGENTS[agent]} goes on with other work meanwhile.")
    else:
        subject = request_tokens[refused["request"]]
        parent = au.STARTED_BY.get(agent)
        if parent:
            subject = guard.exchange(subject, guard.actor_token(parent, at), None, at)
        scope = None
        if parent:
            passed = next(r for r in night.REQUESTS if r.id == refused["request"]).sub[1]
            scope = set(guard.read(subject)["scope"].split()) & set(passed)
        fresh = guard.exchange(subject, guard.actor_token(agent, at), scope, at)
        again = guard.check(fresh, au.proof(guard.secret(agent), fresh, refused["right"], refused["target"]),
                            refused["right"], refused["target"], at)
        said = (f"The {au.AGENTS[agent]} got its own new token and sent the action again: "
                + ("let through." if again.ok else f"stopped. {again.limit}"))
    return {"ran": ran, "note": note, "call": call, "result": said, "refusal": refused["refusal"]}


@app.get("/agents.txt", include_in_schema=False)
@app.get("/llms.txt", include_in_schema=False)
def agents_txt():
    return FileResponse(STATIC / "agents.txt", media_type="text/plain")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
