from __future__ import annotations

import re

from change_router.data import BY_ID, JARGON, REQUESTS, ROUTES


def route(req: dict) -> str:
    if req["core"]:
        return "upstream" if req["generic"] >= 3 else "extension"
    return "config" if req["values_only"] else "customer_module"


def effort_days(req: dict) -> int:
    return 2 + 3 * req["core"] + 2 * req["model"] + 2 * req["pii"] + (0 if req["values_only"] else 1)


def checks(req: dict, r: str) -> list[dict]:
    out = []
    if req["model"]:
        out.append({"check": "Model-risk validation signed off before it is switched on", "blocking": True, "why": "a changed model is a changed decision-maker in a regulated bank"})
    if req["pii"]:
        out.append({"check": "Redaction test on realistic data and a data-location review", "blocking": True, "why": "customer identifiers must not leave the bank's boundary or reach logs"})
    if req["core"]:
        out.append({"check": f"Contract test on the core interface, flag `{req['id']}` off by default", "blocking": True, "why": "the change must not alter behaviour for other customers"})
    if r == "customer_module":
        out.append({"check": "Named owner and a review date in six months", "blocking": False, "why": "customer-only code is the part that drifts from the product"})
    out.append({"check": "Every automated decision writes an audit event", "blocking": False, "why": "examiners ask who or what decided, and when"})
    return out


def _sentence(*parts: str) -> str:
    return " ".join(p for p in parts if p)


def briefs(req: dict, r: str, days: int, blocking: list[str]) -> dict:
    meta = ROUTES[r]
    gate = "Switch-on waits for: " + "; ".join(b.lower() for b in blocking) + "." if blocking else "Nothing blocks switch-on."
    exec_ = _sentence(f"We will {req['plain']}.", f"We expect about {days} working days.", "A person checks it before it goes live." if blocking else "It needs no special approval.")
    cust = _sentence(
        f"Request: {req['title']}.", f"Where it lands: {meta['where']}.", f"Estimate: {days} working days after your inputs arrive.",
        "What we need from you: " + {"upstream": "a sample of the data it must handle and your acceptance criteria", "extension": "your endpoint or format spec and a test environment", "config": "the values to load and an owner who can confirm them",
                                       "customer_module": "the template or source data and an owner for the code"}[r] + ".", gate)
    core = _sentence(
        f"Area: {req['owner_area']}.", f"Route: {meta['label']} ({meta['rule']}).",
        {"upstream": f"Implement generically, flag `{req['id']}`, default off; the bank enables it per tenant.", "extension": "Add the smallest hook; keep every bank-specific line in the customer package; no default behaviour changes.",
         "config": "No code change; validate the values against the schema at load.", "customer_module": "No core diff; package imports only the public API, so core releases cannot break it silently."}[r], gate)
    return {"executive": exec_, "customer_engineers": cust, "core_team": core}


def readability(text: str) -> dict:
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]
    longest = max((len(s.split()) for s in sentences), default=0)
    found = sorted({j for j in JARGON if re.search(r"\b" + re.escape(j) + r"\b", text, re.I)})
    return {"sentences": len(sentences), "longest_sentence_words": longest, "jargon": found, "plain": longest <= 22 and not found}


def analyse(req: dict) -> dict:
    r = route(req)
    days = effort_days(req)
    cs = checks(req, r)
    blocking = [c["check"] for c in cs if c["blocking"]]
    b = briefs(req, r, days, blocking)
    return {"id": req["id"], "title": req["title"], "route": r, "route_label": ROUTES[r]["label"], "where": ROUTES[r]["where"], "rule": ROUTES[r]["rule"], "days": days,
            "checks": cs, "blocking": blocking, "briefs": b, "exec_readability": readability(b["executive"])}


def custom(title: str, core: bool, generic: int, values_only: bool, model: bool, pii: bool) -> dict:
    req = {"id": "custom", "title": title, "core": core, "generic": generic, "values_only": values_only, "model": model, "pii": pii, "plain": "make the change you asked for", "owner_area": "to be assigned"}
    return analyse(req)


def all_requests() -> list[dict]:
    return [analyse(r) for r in REQUESTS]


def one(rid: str) -> dict | None:
    return analyse(BY_ID[rid]) if rid in BY_ID else None
