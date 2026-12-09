"""Manager brief. The model phrases; code checks every number and name it used."""
from __future__ import annotations

import re

from playbook import invoices, llm, plan
from playbook.data import LOCATIONS, TOMORROW
from playbook.forecast import predict


def usd(c: int) -> str:
    return f"${c / 100:,.0f}"


def facts(loc: str) -> dict:
    f = predict(loc, TOMORROW)
    st = plan.staffing(loc, f["covers"])
    od = [o for o in plan.orders(loc, f["covers"]) if o["cases"]]
    inv = [c for c in invoices.run() if c["loc"] == loc]
    return {"loc": loc, "name": LOCATIONS[loc]["name"], "covers": f["covers"], "forecast": f,
            "staffing": st, "orders": od, "invoice_flags": inv}


def template(fx: dict) -> str:
    st = fx["staffing"]
    ev = fx["forecast"]["events"]
    s = f"{fx['name']} should see {fx['covers']} covers tomorrow"
    s += f" ({ev[0]['name']})." if ev else "."
    if st["action"] == "hold":
        s += f" The {st['scheduled_hours']:g} scheduled hours match the {st['needed_hours']:g} needed."
    else:
        s += (f" {st['needed_hours']:g} labor hours are needed against {st['scheduled_hours']:g} "
              f"scheduled: {st['action']} {st['hours']:g} hours ({usd(st['cents'])}).")
    if fx["orders"]:
        o = fx["orders"][0]
        s += f" Order {o['cases']} cases of {o['label']}."
    for c in fx["invoice_flags"]:
        s += f" Invoice {c['inv']} line {c['line']} overcharges {usd(c['cents'])} ({c['kind']})."
    return s


def allowed_numbers(fx: dict) -> set[str]:
    nums = {str(fx["covers"])}
    st = fx["staffing"]
    for v in (st["needed_hours"], st["scheduled_hours"], st["hours"]):
        nums |= {f"{v:g}", f"{v:.1f}"}
    nums.add(f"{st['cents'] / 100:,.0f}")
    for o in fx["orders"]:
        nums |= {str(o["cases"]), str(o["qty"]), f"{o['need']:g}"}
    for c in fx["invoice_flags"]:
        nums |= {f"{c['cents'] / 100:,.0f}", c["inv"].split("-")[1], str(c["line"])}
    for e in fx["forecast"]["events"]:
        nums |= set(re.findall(r"\d+", e["name"]))
    return nums


def check(text: str, fx: dict) -> str | None:
    for name in (v["name"] for k, v in LOCATIONS.items() if k != fx["loc"]):
        if name.split()[0].lower() in text.lower():
            return f"names another location ({name})"
    ok = allowed_numbers(fx)
    for tok in re.findall(r"\d[\d,]*\.?\d*", text):
        tok = tok.rstrip(".,")
        if tok not in ok and tok.replace(",", "") not in {x.replace(",", "") for x in ok}:
            return f"number {tok} was not computed"
    return None


SYSTEM = ("You write a short morning brief for a restaurant manager from FACTS only. Use at most 4 "
          "sentences, plain words, no markdown. Use only numbers that appear in FACTS. Do not name "
          "any other location.")


def write(loc: str, visitor: str = "") -> dict:
    fx = facts(loc)
    fb = template(fx)
    prompt = f"FACTS: {fb}"
    out = llm.chat(SYSTEM, prompt, fb, visitor, max_tokens=180)
    if out["tier"] != "offline":
        bad = check(out["text"], fx)
        if bad:
            out = {"text": fb, "tier": "offline", "label": f"deterministic template (model reply rejected: {bad})"}
    return {"facts": fx, **out}
