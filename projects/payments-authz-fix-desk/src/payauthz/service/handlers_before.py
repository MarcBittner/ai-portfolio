"""Payments API handlers, as found."""
from .errors import Forbidden, NotFound


def get_transfer(db, who, req):
    transfer = db["transfers"].get(req["id"])
    if transfer is None:
        raise NotFound("no such transfer")
    return transfer


def create_transfer(db, who, req):
    if who.get("role") != "operator":
        raise Forbidden("operators only")
    source = db["accounts"][req["source"]]
    source["balance"] -= req["amount"]
    return {"status": "queued", "from": source["id"], "amount": req["amount"]}


def refund_payment(db, who, req):
    payment = db["payments"].get(req["id"])
    if payment is None or payment["org"] != who["org"]:
        raise NotFound("no such payment")
    payment["status"] = "refunded"
    return payment


def approve_payout(db, who, req):
    payout = db["payouts"].get(req["id"])
    if payout is None or payout["org"] != who["org"]:
        raise NotFound("no such payout")
    if who["role"] != "approver":
        raise Forbidden("approvers only")
    payout["status"] = "released"
    return payout


def update_webhook(db, who, req):
    hook = db["webhooks"].get(req["id"])
    if hook is None or hook["org"] != who["org"]:
        raise NotFound("no such webhook")
    if who["role"] != "operator":
        raise Forbidden("operators only")
    hook.update(req["body"])
    return hook


def adjust_ledger(db, who, req):
    if who["kind"] != "service":
        raise Forbidden("internal services only")
    account = db["accounts"][req["account"]]
    account["balance"] += req["amount"]
    return {"account": account["id"], "balance": account["balance"]}


def get_balance(db, who, req):
    mine = {a["id"]: a for a in db["accounts"].values() if a["org"] == who.get("org")}
    if req["account"] not in mine:
        raise NotFound("no such account")
    return {"account": req["account"], "balance": mine[req["account"]]["balance"]}


def get_fx_rate(db, who, req):
    return {"pair": req["pair"], "rate": db["rates"][req["pair"]]}
