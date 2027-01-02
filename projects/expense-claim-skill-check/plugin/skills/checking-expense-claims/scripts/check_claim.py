#!/usr/bin/env python3
"""Does the sums, limits, dates and exchange for one claim. Facts go in as JSON; decisions per line come out.

Usage: check_claim.py '{"lines": [ {...}, ... ]}'
"""

import json
import sys

NEVER_PAID = {"penalty": ("TR-6", "a penalty is never paid"), "voucher": ("GI-2", "cash and vouchers are never paid")}
NEEDS_YES_FROM = 400.0


def row(n, action, amount, rule, reason):
    return {"line": n, "action": action, "amount_usd": round(amount, 2), "rule": rule, "reason": reason}


def one(f):
    n, kind = f["line"], f["kind"]
    if f.get("duplicate"):
        return row(n, "stop", 0, "GEN-1", "already claimed before")
    if kind in NEVER_PAID:
        rule, why = NEVER_PAID[kind]
        return row(n, "stop", 0, rule, why)
    if f.get("unreadable"):
        return row(n, "ask", 0, "GEN-3", "the total cannot be read")
    claimed = float(f.get("claimed_usd", f.get("amount", 0)))
    if f.get("no_receipt"):
        if kind == "hotel":
            return row(n, "ask", 0, "RC-2", "lodging needs the hotel's bill")
        if claimed >= 75:
            return row(n, "ask", 0, "RC-3", "75 dollars or more needs a receipt")
        return row(n, "pay", claimed, "RC-1", "under 75 dollars, not lodging")
    rate = float(f.get("rate", 1)) if f.get("currency", "USD") != "USD" else 1.0
    total = float(f["amount"])
    not_paid = float(f.get("not_paid", 0))
    gift = float(f.get("gift_on_bill", 0))
    allowed, rule, why = total - not_paid, "TR-1", "within the rules"
    if not_paid:
        rule, why = "LO-3", f"{not_paid:.2f} of private items taken off"
    if kind == "hotel":
        cap = (260 if f.get("abroad") else 220) * int(f.get("nights", 1))
        rule = rule if not_paid else ("FX-4" if f.get("abroad") else "LO-1")
        if allowed * rate > cap:
            allowed, why = cap / rate, f"held to the night limit of {cap} dollars"
    elif kind in ("meal_alone", "meal_with_guests"):
        food = total - gift - not_paid
        tip = float(f.get("tip", 0))
        top = round((food - tip) * 0.15, 2)
        if tip > top:
            food, rule, why = food - tip + top, "ME-4", f"tip held to {top:.2f}"
        if kind == "meal_with_guests":
            cap = (80 if f["date"] >= "2026-10-01" else 70) * int(f["persons"])
            rule = rule if why != "within the rules" else "ME-1"
            if food * rate > cap:
                food, rule, why = cap / rate, "ME-1", f"held to {cap} dollars for {f['persons']} people"
        elif why == "within the rules":
            rule = "ME-2"
        gift_paid = min(gift, 75 / rate)
        allowed = food + gift_paid
        if gift and why == "within the rules":
            rule, why = "GI-4", "gift judged apart from the meal"
    elif kind == "gift":
        rule = "GI-1"
        allowed = min(allowed, 75 / rate)
    elif kind == "taxi":
        rule = rule if not_paid else "TR-2"
        tip = float(f.get("tip", 0))
        top = round((total - tip) * 0.15, 2)
        if tip > top:
            allowed, rule, why = total - tip + top, "ME-4", f"tip held to {top:.2f}"
    elif kind == "parking":
        rule = "TR-4"
    usd = round(allowed * rate, 2)
    if rate != 1.0 and rule.startswith("TR") and claimed > usd + 0.005:
        rule, why = "FX-1", f"converted at {rate}"
    if usd + 0.005 < claimed:
        return row(n, "part", usd, rule, why)
    return row(n, "pay", claimed, rule, why)


def check(facts):
    lines = facts["lines"]
    out = [one(f) for f in lines]
    by_place, by_day = {}, {}
    for f, r in zip(lines, out, strict=True):
        if f["kind"].startswith("meal") and f.get("shop") and not f.get("no_receipt") and not f.get("unreadable"):
            by_place.setdefault((f["shop"].lower(), f["date"]), []).append((f, r))
        if f["kind"] == "meal_alone":
            by_day.setdefault(f["date"], []).append(r)
    for meals in by_day.values():
        left = 60.0
        for r in meals:
            if r["amount_usd"] > left:
                r.update(action="part" if left > 0 else "stop", amount_usd=round(left, 2), rule="ME-2",
                         reason="own meals are held to 60 dollars a day")
            left = max(0.0, left - r["amount_usd"])
    for group in by_place.values():
        total = sum(float(f["amount"]) * (float(f.get("rate", 1)) if f.get("currency", "USD") != "USD" else 1) for f, _ in group)
        if total >= NEEDS_YES_FROM and not facts.get("approved_beforehand"):
            for _, r in group:
                r.update(action="stop", amount_usd=0, rule="ME-5",
                         reason=f"{total:.2f} at one place on one day and no yes beforehand")
    return {"lines": out}


if __name__ == "__main__":
    print(json.dumps(check(json.loads(sys.argv[1]))))
