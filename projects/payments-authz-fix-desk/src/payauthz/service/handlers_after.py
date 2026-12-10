"""Payments API handlers, using the shared authorization library."""
from . import authkit
from .errors import NotFound


def get_transfer(db, who, req):
    return authkit.load(db, "transfers", req["id"], who, "transfer:read")


def create_transfer(db, who, req):
    source = authkit.load(db, "accounts", req["source"], who, "transfer:create")
    source["balance"] -= req["amount"]
    return {"status": "queued", "from": source["id"], "amount": req["amount"]}


def refund_payment(db, who, req):
    payment = authkit.load(db, "payments", req["id"], who, "payment:refund")
    payment["status"] = "refunded"
    return payment


def approve_payout(db, who, req):
    payout = authkit.load(db, "payouts", req["id"], who, "payout:approve")
    authkit.second_person(who, payout)
    payout["status"] = "released"
    return payout


def update_webhook(db, who, req):
    hook = authkit.load(db, "webhooks", req["id"], who, "webhook:write")
    hook.update(authkit.only(req["body"], {"url", "enabled"}))
    return hook


def adjust_ledger(db, who, req):
    account = authkit.load(db, "accounts", req["account"], who, "ledger:adjust")
    account["balance"] += req["amount"]
    return {"account": account["id"], "balance": account["balance"]}


def get_balance(db, who, req):
    mine = {a["id"]: a for a in db["accounts"].values() if a["org"] == who.get("org")}
    if req["account"] not in mine:
        raise NotFound("no such account")
    return {"account": req["account"], "balance": mine[req["account"]]["balance"]}


@authkit.public
def get_fx_rate(db, who, req):
    return {"pair": req["pair"], "rate": db["rates"][req["pair"]]}
