from __future__ import annotations

import json
import os
from collections import OrderedDict
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

from . import auth, data, ledger, review
from .evaluate import run as run_eval

app = FastAPI(title="asset-custody-ledger", version="0.1.0")
STATIC = Path(__file__).parent / "static"
MAX_WORKSPACES = 40
_workspaces: OrderedDict[str, ledger.Vault] = OrderedDict()
_eval: dict[str, Any] = {}
BAYS = {"gold-1kg": "A", "gold-100g": "B", "watch-diver": "C", "card-graded": "D"}


class Ctx:
    def __init__(self, ws: str, role: str, account: str | None, vault: ledger.Vault, visitor: str):
        self.ws, self.role, self.account, self.vault, self.visitor = ws, role, account, vault, visitor

    @property
    def actor(self) -> str:
        return "ops:maya" if self.role == "ops" else f"customer:{self.account}"


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _workspace(ws: str | None, create: bool) -> tuple[str, ledger.Vault]:
    if ws and ws in _workspaces:
        _workspaces.move_to_end(ws)
        return ws, _workspaces[ws]
    if not create:
        raise HTTPException(410, "workspace expired: reload the page")
    ws = ws if ws and len(ws) == 12 and ws.isalnum() else os.urandom(6).hex()
    _workspaces[ws] = ledger.seeded()
    while len(_workspaces) > MAX_WORKSPACES:
        _workspaces.popitem(last=False)
    return ws, _workspaces[ws]


def ctx(req: Request) -> Ctx:
    h = req.headers.get("authorization", "")
    claims = auth.read_token(h[7:]) if h.startswith("Bearer ") else None
    if not claims:
        raise HTTPException(401, "missing or invalid token")
    ws, vault = _workspace(claims.get("ws"), create=False)
    return Ctx(ws, claims["role"], claims.get("account"), vault, _visitor(req))


def ops(c: Ctx = Depends(ctx)) -> Ctx:
    if c.role != "ops":
        raise HTTPException(403, "operations role required")
    return c


def customer(c: Ctx = Depends(ctx)) -> Ctx:
    if c.role != "customer":
        raise HTTPException(403, "customer role required")
    return c


class Login(BaseModel):
    role: str
    account: str | None = None
    workspace: str | None = Field(default=None, max_length=12)


class IntakeIn(BaseModel):
    account: str
    sku: str
    serial: str = Field(max_length=20)
    weight_g: float = Field(gt=0, lt=5000)
    fineness: float | None = Field(default=None, gt=0, le=1)
    value_usd: int = Field(ge=0, le=5_000_000)
    grade: int | None = Field(default=None, ge=1, le=10)
    note: str = Field(max_length=600)

    @field_validator("account")
    @classmethod
    def _acct(cls, v: str) -> str:
        if v not in data.ACCOUNTS:
            raise ValueError("unknown account")
        return v

    @field_validator("sku")
    @classmethod
    def _sku(cls, v: str) -> str:
        if v not in data.SPECS:
            raise ValueError("unknown sku")
        return v


class Review(BaseModel):
    use_llm: bool = False


class Decide(BaseModel):
    action: str
    reason: str = Field(default="", max_length=300)


class Undo(BaseModel):
    seq: int
    reason: str = Field(default="", max_length=300)


class Transfer(BaseModel):
    to: str


class Ship(BaseModel):
    destination: str = Field(max_length=80)


class WebhookReq(BaseModel):
    bad_signature: bool = False
    replay: bool = False


def _fail(e: ledger.LedgerError) -> HTTPException:
    return HTTPException(e.status, e.msg)


def _asset_visible(c: Ctx, a: dict[str, Any] | None) -> dict[str, Any]:
    if a is None or (c.role == "customer" and a["account"] != c.account):
        raise HTTPException(404, "asset not found")
    return a


def _history(vault: ledger.Vault, a: dict[str, Any]) -> list[dict[str, Any]]:
    keys = {a["id"], a["intake_id"]}
    rows = vault.rows()
    gone = {e["reverses"] for e in rows if e["type"] == "REVERSAL"}
    return [{**_public(e), "reversed": e["seq"] in gone} for e in rows if ledger.touch(e) & keys]


def _public(e: dict[str, Any]) -> dict[str, Any]:
    p = {k: v for k, v in e["payload"].items() if k != "intake"}
    return {**{k: e[k] for k in ("seq", "subject", "type", "actor", "role", "account", "reverses",
                                 "ts", "hash", "prev_hash")}, "payload": p}


def _intake_view(vault: ledger.Vault, i: dict[str, Any]) -> dict[str, Any]:
    r = vault.reviews.get(i["id"])
    return {**i, "kyc": data.ACCOUNTS[i["account"]]["kyc"], "account_name": data.ACCOUNTS[i["account"]]["name"],
            "review": r}


def _serials(vault: ledger.Vault, skip: str = "") -> set[str]:
    return {a["serial"] for a in vault.project()["assets"].values()
            if a["intake_id"] != skip} - {""}


@app.get("/health")
def health() -> dict[str, Any]:
    from . import llm
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.post("/api/login")
def login(req: Login) -> dict[str, Any]:
    if req.role not in ("ops", "customer"):
        raise HTTPException(400, "role must be ops or customer")
    if req.role == "customer" and req.account not in data.ACCOUNTS:
        raise HTTPException(400, "unknown account")
    ws, _ = _workspace(req.workspace, create=True)
    acct = req.account if req.role == "customer" else None
    return {"token": auth.make_token(ws, req.role, acct), "workspace": ws, "role": req.role, "account": acct,
            "accounts": {k: v["name"] for k, v in data.ACCOUNTS.items()}}


@app.get("/api/me")
def me(c: Ctx = Depends(ctx)) -> dict[str, Any]:
    return {"workspace": c.ws, "role": c.role, "account": c.account}


@app.get("/api/intakes")
def intakes(c: Ctx = Depends(ops)) -> dict[str, Any]:
    st = c.vault.project()["intakes"]
    rows = [_intake_view(c.vault, i) for i in st.values() if i["id"] > "IN-100"]
    return {"intakes": rows, "specs": {k: v["name"] for k, v in data.SPECS.items()}}


@app.post("/api/intakes/{iid}/review")
def do_review(iid: str, req: Review, c: Ctx = Depends(ops)) -> dict[str, Any]:
    i = c.vault.project()["intakes"].get(iid)
    if i is None:
        raise HTTPException(404, "intake not found")
    r = review.run(i, data.ACCOUNTS[i["account"]]["kyc"], _serials(c.vault, iid), req.use_llm, c.visitor)
    c.vault.reviews[iid] = r
    return r


def _review_block(vault: ledger.Vault, iid: str) -> dict[str, Any] | None:
    r = vault.reviews.get(iid)
    if not r:
        return None
    return {"recommendation": r["recommendation"], "reader": r["reader"]["source"],
            "model_answered": r["reader"]["model_answered"],
            "flags": [{"code": f["code"], "source": f["source"]} for f in r["flags"]]}


@app.post("/api/intakes/{iid}/decide")
def decide(iid: str, req: Decide, c: Ctx = Depends(ops)) -> dict[str, Any]:
    v = c.vault
    with v.lock:
        st = v.project()
        i = st["intakes"].get(iid)
        if i is None:
            raise HTTPException(404, "intake not found")
        if req.action not in ("hold", "release", "accept", "reject"):
            raise HTTPException(400, "unknown action")
        need = {"hold": "received", "release": "held", "accept": "received", "reject": None}[req.action]
        if (need and i["status"] != need) or (need is None and i["status"] not in ("received", "held")):
            raise HTTPException(409, f"cannot {req.action} an intake that is {i['status']}"
                                     + (" (release the hold first)" if i["status"] == "held" else ""))
        rv = v.reviews.get(iid) or review.run(i, data.ACCOUNTS[i["account"]]["kyc"], _serials(v, iid))
        payload: dict[str, Any] = {"reason": req.reason.strip(), "review": _review_block(v, iid),
                                   "ai_assisted": bool(rv["reader"]["model_answered"] and iid in v.reviews)}
        if req.action in ("release", "reject") and len(payload["reason"]) < 10:
            raise HTTPException(409, "a reason of at least 10 characters is required")
        if req.action == "hold" and not payload["reason"]:
            payload["reason"] = "; ".join(f["title"] for f in rv["flags"]) or "manual hold"
        if req.action == "accept":
            blocking = [f for f in rv["flags"] if f["code"] in review.rules.BLOCKING]
            if blocking:
                raise HTTPException(409, "cannot accept: " + "; ".join(f["title"] for f in blocking)
                                    + ". These cannot be overridden.")
            held = [f for f in rv["flags"] if f["severity"] == "hold"]
            if held and len(payload["reason"]) < 10:
                raise HTTPException(409, "override reason (10+ characters) required: "
                                         + "; ".join(f["title"] for f in held))
            n = len([a for a in st["assets"].values() if a["sku"] == i["sku"]])
            payload["asset_id"] = f"AS-{len(v.rows()) + 1:03d}"
            payload["location"] = f"{BAYS[i['sku']]}-{n // 4 + 1:02d}"
        etype = {"hold": "INTAKE_HELD", "release": "INTAKE_RELEASED", "accept": "INTAKE_ACCEPTED",
                 "reject": "INTAKE_REJECTED"}[req.action]
        e = v.append(iid, etype, c.actor, c.role, None, payload)
    return {"event": _public(e)}


@app.post("/api/ledger/undo")
def undo(req: Undo, c: Ctx = Depends(ops)) -> dict[str, Any]:
    try:
        e = c.vault.reverse(req.seq, c.actor, c.role, c.account, req.reason.strip() or "undone by operator")
    except ledger.LedgerError as ex:
        raise _fail(ex) from None
    return {"event": _public(e)}


@app.get("/api/assets")
def assets(c: Ctx = Depends(ctx)) -> dict[str, Any]:
    rows = [a for a in c.vault.project()["assets"].values()
            if c.role == "ops" or a["account"] == c.account]
    return {"assets": [{**a, "account_name": data.ACCOUNTS[a["account"]]["name"],
                        "product": data.SPECS[a["sku"]]["name"]} for a in rows]}


@app.get("/api/assets/{aid}")
def asset(aid: str, c: Ctx = Depends(ctx)) -> dict[str, Any]:
    a = _asset_visible(c, c.vault.project()["assets"].get(aid))
    return {"asset": a, "history": _history(c.vault, a)}


def _owned(c: Ctx, aid: str) -> dict[str, Any]:
    return _asset_visible(c, c.vault.project()["assets"].get(aid))


@app.post("/api/assets/{aid}/transfer")
def transfer(aid: str, req: Transfer, c: Ctx = Depends(customer)) -> dict[str, Any]:
    with c.vault.lock:
        a = _owned(c, aid)
        if a["status"] != "stored":
            raise HTTPException(409, f"asset is {a['status']}, not stored")
        if req.to not in data.ACCOUNTS or req.to == a["account"]:
            raise HTTPException(409, "choose a different, existing account")
        if data.ACCOUNTS[req.to]["kyc"] != "verified":
            raise HTTPException(409, f"{data.ACCOUNTS[req.to]['name']} has not completed identity verification")
        e = c.vault.append(aid, "TRANSFERRED", c.actor, c.role, c.account, {"from": a["account"], "to": req.to})
    return {"event": _public(e)}


@app.post("/api/assets/{aid}/ship")
def ship(aid: str, req: Ship, c: Ctx = Depends(customer)) -> dict[str, Any]:
    with c.vault.lock:
        a = _owned(c, aid)
        if a["status"] != "stored":
            raise HTTPException(409, f"asset is {a['status']}, not stored")
        e = c.vault.append(aid, "SHIP_REQUESTED", c.actor, c.role, c.account, {"destination": req.destination})
    return {"event": _public(e)}


@app.post("/api/assets/{aid}/shipped")
def shipped(aid: str, c: Ctx = Depends(ops)) -> dict[str, Any]:
    with c.vault.lock:
        a = c.vault.project()["assets"].get(aid)
        if a is None or a["status"] != "ship_requested":
            raise HTTPException(409, "no shipment requested for this asset")
        e = c.vault.append(aid, "SHIPPED", c.actor, c.role, None, {"destination": a["destination"]})
    return {"event": _public(e)}


@app.get("/api/ledger")
def ledger_view(c: Ctx = Depends(ctx)) -> dict[str, Any]:
    rows = c.vault.rows()
    gone = {e["reverses"] for e in rows if e["type"] == "REVERSAL"}
    if c.role == "customer":
        st = c.vault.project()["assets"]
        mine = {k for a in st.values() if a["account"] == c.account for k in (a["id"], a["intake_id"])}
        rows = [e for e in rows if ledger.touch(e) & mine]
    return {"events": [{**_public(e), "reversed": e["seq"] in gone} for e in rows][-60:]}


@app.get("/api/ledger/verify")
def verify(c: Ctx = Depends(ops)) -> dict[str, Any]:
    return ledger.verify_rows(c.vault.rows())


@app.post("/api/ledger/tamper-check")
def tamper(c: Ctx = Depends(ops)) -> dict[str, Any]:
    try:
        return c.vault.tamper_check()
    except ledger.LedgerError as ex:
        raise _fail(ex) from None


@app.post("/api/demo/webhook-request")
def webhook_request(req: WebhookReq, c: Ctx = Depends(ctx)) -> dict[str, Any]:
    v = c.vault
    if req.replay and v.last_webhook and not req.bad_signature:
        body, key = v.last_webhook
    else:
        n = v.next_intake
        body = json.dumps({"account": "ACC-2", "sku": "gold-100g", "serial": f"NV4{n:05d}",
                           "weight_g": 100.05, "fineness": 0.9999, "value_usd": 8500,
                           "note": f"100 g bar, serial NV4{n:05d}. Marketplace order {5000 + n}."},
                          sort_keys=True).encode()
        key = f"evt-{c.ws}-{n}"
        if not req.bad_signature:
            v.last_webhook = (body, key)
    secret = auth.partner_secret(c.ws if not req.bad_signature else c.ws + "x")
    return {"url": "/api/webhooks/intake",
            "headers": {"x-workspace": c.ws, "x-idempotency-key": key,
                        "x-signature": auth.sign_body(secret, body)},
            "body": body.decode()}


@app.post("/api/webhooks/intake")
async def webhook(req: Request) -> dict[str, Any]:
    raw = await req.body()
    ws = req.headers.get("x-workspace", "")
    if ws not in _workspaces:
        raise HTTPException(410, "workspace expired: reload the page")
    if not auth.signature_ok(ws, raw, req.headers.get("x-signature", "")):
        raise HTTPException(401, "signature does not match the body")
    key = req.headers.get("x-idempotency-key", "")
    v = _workspaces[ws]
    with v.lock:
        if key and key in v.idem:
            return {"duplicate": True, "intake_id": v.idem[key]}
        try:
            body = IntakeIn.model_validate_json(raw)
        except ValueError as ex:
            raise HTTPException(422, f"invalid intake: {str(ex)[:160]}") from None
        iid = f"IN-{v.next_intake}"
        v.next_intake += 1
        v.append(iid, "INTAKE_RECEIVED", "partner:meridian", "partner", None,
                 {"intake": {**body.model_dump(), "id": iid, "partner": "meridian"}, "idempotency_key": key})
        if key:
            v.idem[key] = iid
    return {"duplicate": False, "intake_id": iid}


@app.get("/api/eval")
def eval_ep() -> dict[str, Any]:
    if "r" not in _eval:
        _eval["r"] = run_eval()
    return _eval["r"]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
