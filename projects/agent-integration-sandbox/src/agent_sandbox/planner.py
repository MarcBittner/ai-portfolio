"""Deterministic planner and router. The router decides whether a request needs an
agent at all: a single read-only call is a plain tool call with no model involved."""

import re
from dataclasses import dataclass

VIN_IN = re.compile(r"\b[A-Z0-9]{17}\b")
DEAL_IN = re.compile(r"\bD-\d{4}\b", re.I)
MONEY = re.compile(r"\$\s?(\d[\d,]*)|\b(\d[\d,]*)\s*(?:dollars|bucks)\b", re.I)
DAYS = re.compile(r"\b(\d{1,3})\s*\+?\s*days?\b", re.I)


@dataclass
class Plan:
    intent: str
    steps: list[str]
    deal_id: str = ""
    vin: str = ""
    amount: int = 0
    status: str = ""
    min_days: int = 60
    only_open: bool = False

    @property
    def route(self) -> str:
        if not self.steps:
            return "abstain"
        write = self.steps[-1].startswith("propose_")
        return "agent" if len(self.steps) > 1 or write else "direct"

    @property
    def tier(self) -> str:
        if self.route != "agent":
            return "none"
        return "large" if self.steps[-1].startswith("propose_") else "small"


def _amount(text: str) -> int:
    m = MONEY.search(DEAL_IN.sub(" ", text))
    return int((m.group(1) or m.group(2)).replace(",", "")) if m else 0


def plan(question: str) -> Plan:
    q = question.strip()
    low = q.lower()
    deal = (DEAL_IN.search(q).group(0).upper() if DEAL_IN.search(q) else "")
    vin = (VIN_IN.search(q.upper()).group(0) if VIN_IN.search(q.upper()) else "")
    amount = _amount(q)
    if deal and "refund" in low:
        return Plan("refund", ["list_deals", "propose_deposit_refund"], deal_id=deal,
                    amount=amount)
    if deal and re.search(r"price|discount|take .* off|knock|reduce|adjust", low):
        return Plan("price", ["list_deals", "get_vehicle", "propose_price_adjustment"],
                    deal_id=deal, amount=amount)
    if vin and re.search(r"repair|service|\bro\b|shop|work order", low):
        return Plan("service", ["get_vehicle", "get_repair_orders"], vin=vin,
                    only_open="open" in low)
    if vin:
        return Plan("vehicle", ["get_vehicle"], vin=vin)
    if deal:
        return Plan("deal", ["list_deals"], deal_id=deal)
    if "deal" in low:
        status = ("pending" if "pending" in low else "funded" if "funded" in low
                  else "contracts_in_transit" if "transit" in low else "")
        return Plan("deals", ["list_deals"], status=status)
    if re.search(r"aged|stale|days|sitting|old", low) and re.search(
            r"inventory|stock|vehicle|car|unit|lot", low):
        d = DAYS.search(q)
        return Plan("aged", ["find_aged_inventory"], min_days=int(d.group(1)) if d else 60)
    return Plan("none", [])


def rule_args(p: Plan, step: int, history: list[dict]) -> dict | None:
    tool = p.steps[step]
    if tool == "find_aged_inventory":
        return {"min_days": p.min_days}
    if tool == "list_deals":
        args = {}
        if p.deal_id:
            args["deal_id"] = p.deal_id
        if p.status:
            args["status"] = p.status
        return args
    if tool == "get_vehicle":
        if p.vin:
            return {"vin": p.vin}
        deals = _data(history, "list_deals").get("deals") or []
        return {"vin": deals[0]["vin"]} if deals else None
    if tool == "get_repair_orders":
        args = {"vin": p.vin}
        if p.only_open:
            args["status"] = "open"
        return args
    if tool.startswith("propose_"):
        if not p.amount or not (_data(history, "list_deals").get("deals") or []):
            return None
        return {"deal_id": p.deal_id, "amount": p.amount}
    return None


def _data(history: list[dict], tool: str) -> dict:
    for h in history:
        if h["tool"] == tool and h["ok"]:
            return h["data"]
    return {}
