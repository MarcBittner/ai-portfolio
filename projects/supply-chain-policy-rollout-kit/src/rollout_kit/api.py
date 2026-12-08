from __future__ import annotations

import json
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel

from rollout_kit import __version__, hook, playbook, rulegen
from rollout_kit.data import ALLOWLIST, APPROVERS, AS_OF, CUSTOMER_REQUESTS, REPOS
from rollout_kit.explain import explain
from rollout_kit.scan import DEFAULT_RULES, ManifestError, guess_eco, scan_repo, validate_rule
from rollout_kit.tune import score, tuned

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="supply-chain-policy-rollout-kit", version=__version__)
MAX_MANIFEST = 20_000


class Tenant:
    def __init__(self):
        self.custom: list[dict] = []
        self.receiver = hook.Receiver()
        self.next_id = 1

    @property
    def rules(self) -> list[dict]:
        return DEFAULT_RULES + self.custom


TENANTS: OrderedDict[str, Tenant] = OrderedDict()


def tenant(request: Request) -> Tenant:
    sid = request.headers.get("x-session", "default")[:40]
    if sid not in TENANTS:
        TENANTS[sid] = Tenant()
        while len(TENANTS) > 50:
            TENANTS.popitem(last=False)
    TENANTS.move_to_end(sid)
    return TENANTS[sid]


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _err(msg: str, code: int = 400):
    return JSONResponse({"detail": msg}, status_code=code)


class ScanReq(BaseModel):
    repo: str = ""
    manifest: str = ""


class ExplainReq(BaseModel):
    repo: str
    name: str


class DraftReq(BaseModel):
    text: str


class RuleReq(BaseModel):
    rule: dict
    approver: str = ""
    author: str = "fde"


class SendReq(BaseModel):
    key: str
    mode: str = "ok"


@app.get("/health")
def health():
    return {"ok": True, "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/state")
def state(request: Request):
    t = tenant(request)
    return {"as_of": AS_OF, "repos": {n: {"file": r["file"], "eco": r["eco"], "manifest": r["manifest"],
                                          "distributed": r["distributed"]} for n, r in REPOS.items()},
            "requests": CUSTOMER_REQUESTS, "approvers": APPROVERS, "rules": t.rules,
            "allowlist": ALLOWLIST, "secret": hook.SECRET.decode()}


@app.post("/api/reset")
def reset(request: Request):
    TENANTS[request.headers.get("x-session", "default")[:40]] = Tenant()
    return {"ok": True}


@app.post("/api/scan")
def scan(req: ScanReq, request: Request):
    t = tenant(request)
    if req.repo in REPOS:
        r = REPOS[req.repo]
        manifest, eco, dist = r["manifest"], r["eco"], r["distributed"]
    elif req.manifest.strip():
        manifest, eco, dist = req.manifest, guess_eco(req.manifest), False
    else:
        return _err("pick a repo or paste a manifest")
    if len(manifest) > MAX_MANIFEST:
        return _err("manifest too large for the demo")
    try:
        out = scan_repo(req.repo or "pasted", manifest, eco, t.rules, dist)
    except ManifestError as e:
        return _err(str(e), 422)
    counts = {v: sum(1 for r in out["rows"] if r["verdict"] == v) for v in ("block", "warn", "ok")}
    return {**out, "counts": counts}


@app.post("/api/explain")
def explain_ep(req: ExplainReq, request: Request):
    t = tenant(request)
    if req.repo not in REPOS:
        return _err("explanations are available for the sample repos", 404)
    r = REPOS[req.repo]
    rep = scan_repo(req.repo, r["manifest"], r["eco"], t.rules, r["distributed"])
    row = next((x for x in rep["rows"] if x["name"] == req.name), None)
    if row is None:
        return _err("no such package in that repo", 404)
    if not row["hits"]:
        return _err("nothing was flagged for that package", 409)
    return {**explain(row, _visitor(request)), "package": req.name}


@app.get("/api/alerts")
def alerts(request: Request):
    t = tenant(request)
    rows = tuned(t.rules)
    return {"rows": rows, "score": score(rows)}


@app.post("/api/rule/draft")
def rule_draft(req: DraftReq, request: Request):
    text = req.text.strip()[:300]
    if not text:
        return _err("write what the customer asked for")
    return rulegen.draft(text, _visitor(request))


@app.post("/api/rule/dry-run")
def rule_dry(req: RuleReq, request: Request):
    t = tenant(request)
    try:
        rule = validate_rule(req.rule)
    except (ValueError, AttributeError, TypeError) as e:
        return _err(str(e), 422)
    if any(r["id"] == rule["id"] for r in t.rules):
        return _err(f"a rule named {rule['id']} already exists", 409)
    before = tuned(t.rules)
    after = tuned(t.rules + [rule])
    bk = {r["key"]: r for r in before}
    new = [r for r in after if r["key"] not in bk]
    return {"rule": rule, "new_alerts": new, "before": score(before), "after": score(after)}


@app.post("/api/rule/apply")
def rule_apply(req: RuleReq, request: Request):
    t = tenant(request)
    if req.approver == req.author:
        return _err("the author cannot approve their own rule", 403)
    if req.approver not in APPROVERS:
        return _err("a named customer approver is required", 403)
    try:
        rule = validate_rule(req.rule)
    except (ValueError, AttributeError, TypeError) as e:
        return _err(str(e), 422)
    if any(r["id"] == rule["id"] for r in t.rules):
        return _err(f"a rule named {rule['id']} already exists", 409)
    if len(t.custom) >= 5:
        return _err("demo limit: five customer rules", 409)
    rule["approved_by"] = req.approver
    t.custom.append(rule)
    return {"ok": True, "rules": t.rules, "score": score(tuned(t.rules))}


@app.post("/api/webhook/send")
def webhook_send(req: SendReq, request: Request):
    t = tenant(request)
    a = next((x for x in tuned(t.rules) if x["key"] == req.key), None)
    if a is None:
        return _err("no such alert", 404)
    did = f"dlv-{t.next_id}"
    if req.mode != "replay":
        t.next_id += 1
    else:
        did = f"dlv-{t.next_id - 1}" if t.next_id > 1 else did
    body = hook.payload(a, did)
    sig = hook.sign(body)
    if req.mode == "tamper":
        body = body.replace(a["pkg"].encode(), b"other-package")
    code, res = t.receiver.receive(body, sig, did)
    return {"request": {"headers": {"X-Delivery-Id": did, "X-Signature": sig},
                        "body": json.loads(body)}, "status_code": code, "response": res,
            "outbox": t.receiver.outbox}


@app.post("/hooks/alerts")
async def hooks_alerts(request: Request):
    t = tenant(request)
    body = await request.body()
    code, res = t.receiver.receive(body, request.headers.get("x-signature", ""),
                                   request.headers.get("x-delivery-id", ""))
    return JSONResponse(res, status_code=code)


@app.get("/api/outbox")
def outbox(request: Request):
    return {"outbox": tenant(request).receiver.outbox}


@app.get("/api/playbook")
def playbook_ep(request: Request):
    t = tenant(request)
    rows = tuned(t.rules)
    s = score(rows)
    intro = playbook.intro(s, _visitor(request))
    md = playbook.build(t.rules, rows, s, intro["text"])
    return {"markdown": md, "tier": intro["tier"], "label": intro["label"]}


@app.get("/api/playbook.md")
def playbook_md(request: Request):
    t = tenant(request)
    rows = tuned(t.rules)
    s = score(rows)
    return PlainTextResponse(playbook.build(t.rules, rows, s, "Rollout summary: " + playbook.stats_line(s)),
                             media_type="text/markdown")


