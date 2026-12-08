from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import jwtgate, llm, plan
from .checks import BY_ID, assess
from .evaluate import run as run_eval
from .repos import REPOS, get_repo

app = FastAPI(title="agent-deployment-pipeline", version="0.1.0")
STATIC = Path(__file__).parent / "static"
STORE = plan.Store()


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _state(req: Request, repo: str) -> plan.RepoState:
    if repo not in REPOS:
        raise HTTPException(404, f"unknown repository {repo}")
    sid = req.headers.get("x-session", "")[:40] or "anon"
    return STORE.get(sid, repo, get_repo)


class Repo(BaseModel):
    repo: str
    use_llm: bool = False


class Propose(Repo):
    check: str
    scope: list[str] | None = None


class Approve(BaseModel):
    repo: str
    proposal: str
    approver: str = ""


class Token(BaseModel):
    repo: str
    sample: str


def _phrase(system: str, prompt: str, must: list[str], base: str, visitor: str, use_llm: bool) -> dict[str, Any]:
    """The computed sentence is always the text; model wording is shown beside it, only if it states the computed facts."""
    out: dict[str, Any] = {"text": base, "model": None, "source": "offline rules (model off)"}
    if not use_llm:
        return out
    if not llm.enabled():
        return {**out, "source": "offline rules (no model gateway)"}
    try:
        reply = llm.chat(system, prompt, visitor, 60)
    except llm.LimitReached:
        return {**out, "source": "offline rules (free model limit reached)"}
    if reply is None:
        return {**out, "source": llm.source_label(None)}
    ok = all(re.search(rf"(?<![\w-]){re.escape(m)}(?![\w-])", reply.text) for m in must)
    if ok:
        return {**out, "source": "computed", "model": {"text": reply.text, "source": llm.source_label(reply)}}
    return {**out, "source": llm.source_label(reply, used_fallback=True)}


def summary_text(a: dict[str, Any], ranked: list[dict[str, Any]]) -> str:
    n = len(a["findings"])
    if not n:
        return "Score 100/100. Every gate passes; the deploy stage is ready for approval."
    top = ranked[0]
    return (f"Score {a['score']}/100 with {n} failing checks in {sum(1 for g in a['gates'] if g['failed'])} gates. "
            f"Fix first: {top['title']} ({top['check']}, {top['severity']}).")


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/repos")
def repos() -> list[dict[str, Any]]:
    return [{"id": k, "name": v["name"], "summary": v["summary"]} for k, v in REPOS.items()]


@app.get("/api/files")
def files(req: Request, repo: str, path: str = "") -> dict[str, Any]:
    st = _state(req, repo)
    if path:
        if path not in st.files:
            raise HTTPException(404, "no such file")
        return {"path": path, "text": st.files[path]}
    return {"paths": sorted(st.files)}


@app.post("/api/analyze")
def analyze(body: Repo, req: Request) -> dict[str, Any]:
    st = _state(req, body.repo)
    a = assess(st.files)
    ranked = plan.rank(st.files)
    base = summary_text(a, ranked)
    summ = _phrase(
        "You brief a platform lead. Reply with one plain sentence using only the facts given.",
        (f"Facts: score {a['score']}/100; fix first: {ranked[0]['check']} ({ranked[0]['title']}). "
         f"Write one sentence that states the score as {a['score']}/100 and the id {ranked[0]['check']}.")
        if ranked else "Facts: every check passes. Say so in one sentence.",
        [str(a["score"]), ranked[0]["check"]] if ranked else ["pass"], base, _visitor(req), body.use_llm)
    return {**a, "ranked": ranked, "summary": summ, "limit": plan.LIMIT, "audit": st.audit}


@app.post("/api/propose")
def propose(body: Propose, req: Request) -> dict[str, Any]:
    st = _state(req, body.repo)
    if body.check not in BY_ID:
        raise HTTPException(404, "unknown check")
    if body.check not in {f["check"] for f in assess(st.files)["findings"]}:
        raise HTTPException(409, "that check already passes")
    try:
        p = plan.make_proposal(st.files, body.check, body.scope)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    inst = str(p["blast"]["instances"])
    c = BY_ID[body.check]
    base = (f"{body.check}: fix for \"{c.title}\" touches {len(p['files'])} file(s). {p['blast']['plan_line']} "
            f"Blast radius {inst} of {plan.LIMIT} resource instances.")
    text = _phrase(
        "You write a pull request description for a platform team. Reply with two short sentences, using only the facts given. "
        "Template: <CHECK> fixes <TITLE>. Blast radius: <N> of <LIMIT> resource instances.\n"
        "Example: for Check id X-1: Foo bar. Blast radius 3 of 12. reply: X-1 fixes Foo bar. Blast radius: 3 of 12 resource instances.",
        f"Check id {body.check}: {c.title}. {p['blast']['plan_line']} Blast radius is {inst} of {plan.LIMIT}. "
        f"Say what is fixed, naming {body.check}, and state the blast radius as {inst} of {plan.LIMIT}.",
        [body.check, inst], base, _visitor(req), body.use_llm)
    return plan.propose(st, body.check, body.scope, text)


@app.post("/api/approve")
def approve(body: Approve, req: Request) -> dict[str, Any]:
    st = _state(req, body.repo)
    try:
        return plan.approve(st, body.proposal, body.approver)
    except KeyError:
        raise HTTPException(404, "unknown proposal") from None
    except plan.Forbidden as e:
        raise HTTPException(403, str(e)) from None
    except plan.Conflict as e:
        raise HTTPException(409, str(e)) from None
    except ValueError as e:
        raise HTTPException(422, str(e)) from None


@app.post("/api/apply")
def apply(body: Approve, req: Request) -> dict[str, Any]:
    st = _state(req, body.repo)
    try:
        return plan.apply(st, body.proposal)
    except KeyError:
        raise HTTPException(404, "unknown proposal") from None
    except plan.Conflict as e:
        raise HTTPException(409, str(e)) from None


@app.get("/api/audit")
def audit(req: Request, repo: str) -> list[dict[str, Any]]:
    return _state(req, repo).audit


@app.post("/api/reset")
def reset(body: Repo, req: Request) -> dict[str, bool]:
    STORE.reset(req.headers.get("x-session", "")[:40] or "anon", body.repo)
    return {"ok": True}


@app.get("/api/tokens")
def tokens() -> list[dict[str, str]]:
    return [{"id": k, "label": v[0], "token": v[1]} for k, v in jwtgate.SAMPLES.items()]


@app.post("/api/token")
def token(body: Token, req: Request) -> dict[str, Any]:
    st = _state(req, body.repo)
    if body.sample not in jwtgate.SAMPLES:
        raise HTTPException(404, "unknown sample")
    return jwtgate.evaluate(st.files, jwtgate.SAMPLES[body.sample][1])


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
