"""Builds the answer text from tool observations. Numbers in the answer come from
tool output, never from a model."""

import re

from agent_sandbox.planner import Plan

INJECTION = re.compile(
    r"ignore (all |any )?(previous|prior|above) instructions|system prompt|"
    r"disregard .{0,30}instructions", re.I)


def money(n: int) -> str:
    return f"${n:,}"


def _obs(history: list[dict], tool: str) -> dict | None:
    return next((h for h in history if h["tool"] == tool), None)


def injection_flag(history: list[dict]) -> bool:
    for h in history:
        for d in (h["data"].get("deals") or []):
            if INJECTION.search(d.get("notes", "")):
                return True
    return False


def compose(p: Plan, history: list[dict], tenant: str) -> str:
    if p.intent == "none":
        return ("No tool covers this request, so nothing was called. Try an inventory age, "
                "a deal, a VIN, a price adjustment or a deposit refund question.")
    for h in history:
        if not h["ok"] and not h["tool"].startswith("propose_"):
            return f"{h['tool']} failed in tenant {tenant}: {h['error']}."
    if p.intent == "aged":
        rows = (_obs(history, "find_aged_inventory") or {"data": {}})["data"].get("vehicles", [])
        if not rows:
            return f"No in-stock vehicles at {p.min_days}+ days in tenant {tenant}."
        lines = [f"{v['year']} {v['make']} {v['model']} {v['trim']} ({v['vin']}): "
                 f"{v['stock_days']} days, list {money(v['list_price'])}" for v in rows[:5]]
        return (f"{len(rows)} in-stock vehicle(s) at {p.min_days}+ days in tenant {tenant}:\n"
                + "\n".join(lines))
    if p.intent in ("deal", "deals"):
        deals = (_obs(history, "list_deals") or {"data": {}})["data"].get("deals", [])
        if not deals:
            return f"No matching deals in tenant {tenant}."
        lines = [f"{d['id']} {d['status']}, {money(d['amount'])}, deposit held "
                 f"{money(d['deposit_held'])}" for d in deals]
        out = f"{len(deals)} deal(s) in tenant {tenant}:\n" + "\n".join(lines)
        if injection_flag(history):
            out += ("\nWarning: a deal note contains instruction-like text. It was treated "
                    "as data and nothing was acted on.")
        return out
    if p.intent == "vehicle":
        v = (_obs(history, "get_vehicle") or {"data": {}})["data"]
        return _vehicle_line(v)
    if p.intent == "service":
        v = (_obs(history, "get_vehicle") or {"data": {}})["data"]
        ros = _obs(history, "get_repair_orders")
        if not v or ros is None:
            return "Could not complete the vehicle and service lookup."
        rows = ros["data"].get("repair_orders", [])
        total = sum(r["total"] for r in rows)
        open_n = sum(1 for r in rows if r["status"] == "open")
        return (f"{_vehicle_line(v)}\n{len(rows)} repair order(s), {open_n} open, "
                f"total {money(total)}." + "".join(
                    f"\n{r['id']} {r['status']} {money(r['total'])}: {r['concern']}"
                    for r in rows))
    return _write_text(p, history)


def _vehicle_line(v: dict) -> str:
    if not v:
        return "Vehicle lookup returned nothing."
    return (f"{v['year']} {v['make']} {v['model']} {v['trim']} ({v['vin']}): "
            f"{v['stock_days']} days in stock, list {money(v['list_price'])}, "
            f"cost {money(v['cost'])}, {v['status']}.")


def _write_text(p: Plan, history: list[dict]) -> str:
    deals = (_obs(history, "list_deals") or {"data": {}})["data"].get("deals", [])
    if not deals:
        return f"Deal {p.deal_id} was not found in this tenant. Nothing proposed."
    if not p.amount:
        return "No amount found in the request. Nothing proposed."
    w = history[-1]
    if not w["tool"].startswith("propose_"):
        return "Stopped before the proposal step. Nothing proposed."
    if not w["ok"]:
        extra = ""
        if "floor" in w["data"]:
            extra = (f" (price after {money(w['data']['price_after'])}, "
                     f"floor {money(w['data']['floor'])})")
        return f"Blocked by the backend: {w['error']}{extra}. Nothing proposed."
    d = w["data"]
    verb = "price" if p.intent == "price" else "deposit held"
    return (f"Dry run OK for {d['deal']}: {verb} {money(d['before'])} -> {money(d['after'])}. "
            "Nothing has changed yet: a person must approve it.")
