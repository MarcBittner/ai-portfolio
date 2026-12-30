"""Workflow triage, the labelled test run, delivery into a mock ERP, and the go/no-go."""
from __future__ import annotations

from . import reader
from .data import CATALOGUE, ORDERS

ERP_MODES = {
    "healthy": "ERP answers every time",
    "lost_reply": "ERP saves the order, then the reply is lost",
    "down_once": "ERP rejects the first try of each order",
}


def triage(step: dict) -> dict:
    kind, high = step["input"], step["mistake"] == "high"
    if kind == "judgement":
        way, why = "A person decides", "There is no rule to test an answer against, so software only prepares the facts."
    elif kind == "structured":
        way, why = "Plain API integration", "The fields already exist. A model would add cost and a new way to be wrong."
    elif high:
        way, why = "LLM, checked, with a person on doubts", "It needs reading, and a wrong value costs money, so doubtful cases wait."
    else:
        way, why = "LLM, checked", "Free text needs reading; a wrong value is cheap to put right."
    hours = round(step["per_week"] * step["minutes"] / 60, 1)
    return {**step, "way": way, "why": why, "hours": hours}


def run(rules: set[str], use_llm: bool = False, visitor: str = "") -> dict:
    texts = {o["id"]: o["body"] for o in ORDERS if o["channel"] != "portal"}
    got, source = reader.model_read(texts, visitor) if use_llm else ({}, "pattern reader")
    rows, seen = [], {}
    for o in ORDERS:
        if o["channel"] == "portal":
            p = o["payload"]
            out, why, how = {"sku": p["item_code"], "qty": int(p["units"]), "date": p["ship_by"]}, [], "API mapping"
        else:
            out, why = reader.check(o["body"], got.get(o["id"]) or reader.pattern_read(o["body"]), rules)
            how = "model" if o["id"] in got else "pattern reader"
        key = f"{o['customer']}|{o['po']}"
        if not why and key in seen:
            state = "duplicate"
            if out != seen[key]:
                state, why = "held", ["same PO as an earlier order with different values"]
        else:
            state = "held" if why else "auto"
        if state == "auto":
            seen[key] = out
        right = out == o["truth"]
        rows.append({**{k: o[k] for k in ("id", "channel", "po", "customer", "body")}, "payload": o.get("payload"),
                     "got": out, "truth": o["truth"], "how": how, "state": state, "why": why, "right": right})
    count = {s: sum(r["state"] == s for r in rows) for s in ("auto", "held", "duplicate")}
    count["wrong_auto"] = sum(r["state"] != "held" and not r["right"] for r in rows)
    count["total"] = len(rows)
    return {"rows": rows, "count": count, "source": source}


def valid_order(sku: object, qty: object, date: object) -> dict:
    import datetime as dt

    if sku not in CATALOGUE:
        raise ValueError("sku: choose an item from the catalogue")
    if type(qty) is not int or not 0 < qty <= 10000:
        raise ValueError("qty: give a whole number from 1 to 10000")
    try:
        dt.date.fromisoformat(str(date))
    except ValueError:
        raise ValueError("date: give a date as YYYY-MM-DD") from None
    return {"sku": sku, "qty": qty, "date": str(date)}


def deliver(orders: list[tuple[str, dict]], mode: str) -> dict:
    """Send each (key, order) twice over, as a client's retried batch would; the key makes it land once."""
    erp: dict[str, dict] = {}
    attempts = []
    tried: set[str] = set()
    for _batch in (1, 2):
        for key, order in orders:
            for n in (1, 2, 3):
                first = key not in tried
                tried.add(key)
                if mode == "down_once" and first:
                    attempts.append({"key": key, "try": n, "result": "ERP unavailable, retrying"})
                    continue
                known = key in erp
                erp[f"{key}#{len(attempts)}"] = order
                if mode == "lost_reply" and first:
                    attempts.append({"key": key, "try": n, "result": "saved, reply lost, retrying"})
                    continue
                attempts.append({"key": key, "try": n, "result": "already there, nothing written" if known else "saved"})
                break
    return {"attempts": attempts, "erp": [{"key": k, **v} for k, v in erp.items()]}


def rollout(rules: set[str], decisions: dict[str, dict], mode: str) -> dict:
    tested = run(rules)
    send, open_, wrong, keys = [], [], 0, set()
    for r in tested["rows"]:
        key = f"{r['customer']}|{r['po']}"
        if r["state"] == "auto":
            order = r["got"]
        elif r["state"] == "held":
            d = decisions.get(r["id"])
            if d is None:
                open_.append(r["id"])
                continue
            if d.get("action") == "reject":
                continue
            order = valid_order(d.get("sku"), d.get("qty"), d.get("date"))
        else:
            continue
        wrong += order != r["truth"]
        if key not in keys:
            keys.add(key)
            send.append((key, order))
    sent = deliver(send, mode)
    checks = [
        {"name": "No wrong order gets into the ERP on the labelled set", "ok": wrong == 0, "detail": f"{wrong} wrong"},
        {"name": "Every held message has a person's decision", "ok": not open_, "detail": f"{len(open_)} still waiting"},
        {"name": "Each order is in the ERP exactly once after a full resend", "ok": len(sent["erp"]) == len(send),
         "detail": f"{len(sent['erp'])} records for {len(send)} orders, {len(sent['attempts'])} attempts"},
        {"name": "All three user complaints have a rule", "ok": set(reader.RULES) <= rules,
         "detail": f"{len(rules & set(reader.RULES))} of {len(reader.RULES)} on"},
    ]
    ready = all(c["ok"] for c in checks)
    lines = [f"{'GO' if ready else 'NOT YET'}: first week of order intake with one order desk."]
    lines += [f"{'Passed' if c['ok'] else 'Open'}: {c['name']} ({c['detail']})." for c in checks]
    lines.append("Back out: turn the intake off and retype as before. Records carry customer and PO, so they can be listed and removed.")
    return {"ready": ready, "checks": checks, "note": "\n".join(lines), **sent}
