"""Deterministic planning math. The model never computes a figure."""
from __future__ import annotations

from datetime import date, timedelta

from .data import HOUSEHOLDS, PRICES, RULES, TODAY


def _r(rule: str) -> float:
    return RULES[rule]["value"]


def _lot(h: dict, lot_id: str) -> dict:
    return next(lot for lot in h["lots"] if lot["id"] == lot_id)


def term(acquired: str, today: date = TODAY) -> str:
    return "long" if (today - date.fromisoformat(acquired)).days > 365 else "short"


def tax_on(st: float, lt: float) -> float:
    """Tax on net short/long results after character netting; a net loss gets the capped deduction."""
    if st < 0 <= lt:
        lt, st = lt + st, 0.0
        if lt < 0:
            st, lt = lt, 0.0
    elif lt < 0 <= st:
        st, lt = st + lt, 0.0
        if st < 0:
            lt, st = st, 0.0
    surcharge = _r("R-TAX-03")
    tax = max(st, 0) * (_r("R-TAX-01") + surcharge) + max(lt, 0) * (_r("R-TAX-02") + surcharge)
    net_loss = -(min(st, 0) + min(lt, 0))
    if net_loss:
        tax -= min(net_loss, _r("R-TAX-04")) * _r("R-TAX-01")
    return round(tax, 2)


def disallowed_shares(h: dict, lot: dict, today: date = TODAY) -> int:
    """Shares of a loss sale disallowed because the same symbol was bought inside the window."""
    window = timedelta(days=int(_r("R-TAX-05")))
    bought = sum(
        o["shares"] for o in h["lots"]
        if o["symbol"] == lot["symbol"] and o["id"] != lot["id"]
        and abs(date.fromisoformat(o["acquired"]) - today) <= window
    )
    return min(lot["shares"], bought)


def harvest(household: str, wash_sale: bool, today: date = TODAY) -> dict:
    h = HOUSEHOLDS[household]
    rows, st_loss, lt_loss = [], 0.0, 0.0
    for lot in h["lots"]:
        price = PRICES[lot["symbol"]]
        gain = round((price - lot["basis"]) * lot["shares"], 2)
        if gain >= 0:
            continue
        t = term(lot["acquired"], today)
        dis = disallowed_shares(h, lot, today) if wash_sale else 0
        allowed = round(-gain * (lot["shares"] - dis) / lot["shares"], 2)
        rows.append({"lot": lot["id"], "symbol": lot["symbol"], "term": t, "loss": -gain,
                     "disallowed_shares": dis, "allowed_loss": allowed})
        if t == "short":
            st_loss += allowed
        else:
            lt_loss += allowed
    base = h["realized_ytd"]
    before = tax_on(base["st_gains"], base["lt_gains"])
    after = tax_on(base["st_gains"] - st_loss, base["lt_gains"] - lt_loss)
    return {"lots": rows, "allowed_loss_total": round(st_loss + lt_loss, 2),
            "tax_before": before, "tax_after": after, "tax_saved": round(before - after, 2)}


def rsu_gap(household: str) -> dict:
    h = HOUSEHOLDS[household]
    vests = [g for g in h["rsu"] if g["vest"] >= TODAY.isoformat()]
    if not vests:
        return {"vest": None}
    nxt = min(vests, key=lambda g: g["vest"])
    value = round(nxt["units"] * PRICES[nxt["symbol"]], 2)
    withheld = round(value * _r("R-TAX-06"), 2)
    owed = round(value * _r("R-TAX-01"), 2)
    return {"vest": nxt["vest"], "units": nxt["units"], "symbol": nxt["symbol"], "value": value,
            "withheld": withheld, "owed_at_top_rate": owed, "shortfall": round(owed - withheld, 2)}


def estate(household: str) -> dict:
    h = HOUSEHOLDS[household]
    taxable = sum(e["value"] for e in h["estate"] if e["in_estate"])
    excluded = sum(e["value"] for e in h["estate"] if not e["in_estate"])
    over = max(0, taxable - _r("R-EST-01"))
    return {"taxable_estate": taxable, "excluded": excluded, "exemption": _r("R-EST-01"),
            "over_exemption": over, "estimated_tax": round(over * _r("R-EST-02"), 2),
            "sources": sorted({e["doc"] for e in h["estate"]})}


def gift_check(household: str, donee: str, amount: float, gift_709_rule: bool) -> dict:
    h = HOUSEHOLDS[household]
    used = h["donees"].get(donee, {}).get("annual_used", 0)
    exclusion = _r("R-GIFT-01")
    over = max(0, used + amount - exclusion)
    return {"donee": donee, "amount": amount, "annual_exclusion": exclusion, "over_exclusion": over,
            "needs_form_709": bool(gift_709_rule and over > 0)}


def reconcile(household: str, positions: dict) -> dict:
    ledger: dict[str, int] = {}
    for lot in HOUSEHOLDS[household]["lots"]:
        ledger[lot["symbol"]] = ledger.get(lot["symbol"], 0) + lot["shares"]
    diffs = [{"symbol": s, "ledger": ledger.get(s, 0), "statement": positions.get(s, 0)}
             for s in sorted(set(ledger) | set(positions)) if ledger.get(s, 0) != positions.get(s, 0)]
    return {"matches": not diffs, "discrepancies": diffs}
