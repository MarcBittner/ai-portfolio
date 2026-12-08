"""Call-flow model: build a flow from features, and lint any flow (including one a visitor edits)."""
from __future__ import annotations

from typing import Any

FEATURES = ["account_lookup", "balance", "payment", "crm_note", "hours_routing", "callback"]
TERMINAL = {"end", "transfer"}
MAX_NODES = 40


def normalise_features(features: set[str] | list[str]) -> list[str]:
    f = {x for x in features if x in FEATURES}
    if f & {"balance", "payment"}:
        f.add("account_lookup")
    if "payment" in f:
        f |= {"balance", "crm_note"}
    return [x for x in FEATURES if x in f]


def build_flow(features: list[str]) -> dict[str, Any]:
    f = set(normalise_features(features))
    n: dict[str, dict[str, Any]] = {}
    first = "collect_acct" if "account_lookup" in f else "agent"
    n["welcome"] = {"type": "play", "prompt": "Thank you for calling.", "next": "hours" if "hours_routing" in f else first}
    if "hours_routing" in f:
        closed = "closed_offer" if "callback" in f else "closed_bye"
        n["hours"] = {"type": "condition", "test": "open_hours", "branches": {"open": first, "closed": closed}}
        if "callback" in f:
            n["closed_offer"] = {"type": "collect", "prompt": "We are closed. Enter your ten digit number for a callback.",
                                 "var": "cb_phone", "digits": 10, "next": "cb_api", "on_empty": "closed_bye"}
            n["cb_api"] = {"type": "api", "op": "crm.create_callback", "next": "cb_ok", "on_error": "closed_bye"}
            n["cb_ok"] = {"type": "play", "prompt": "We will call you back first thing tomorrow.", "next": "end"}
        n["closed_bye"] = {"type": "play", "prompt": "We are closed. Please call back during business hours.", "next": "end"}
    if "account_lookup" in f:
        n["collect_acct"] = {"type": "collect", "prompt": "Enter your five digit account number.", "var": "account",
                             "digits": 5, "next": "lookup", "on_empty": "agent"}
        n["lookup"] = {"type": "api", "op": "crm.lookup", "next": "greet", "on_error": "agent"}
        n["greet"] = {"type": "play", "prompt": "Hello {name}.", "next": "menu"}
        branches = {"0": "agent"}
        if "balance" in f:
            branches["1"] = "bal_api"
        if "payment" in f:
            branches["2"] = "pay_bal"
        n["menu"] = {"type": "menu", "prompt": "Press 1 for your balance, 2 to pay it, 0 for an agent.",
                     "branches": branches, "invalid": "agent"}
        if "balance" in f:
            n["bal_api"] = {"type": "api", "op": "billing.balance", "next": "say_bal", "on_error": "agent"}
            n["say_bal"] = {"type": "play", "prompt": "Your balance is {balance} dollars.", "next": "end"}
        if "payment" in f:
            n["pay_bal"] = {"type": "api", "op": "billing.balance", "next": "pay_check", "on_error": "agent"}
            n["pay_check"] = {"type": "condition", "test": "balance_positive", "branches": {"yes": "confirm", "no": "say_zero"}}
            n["say_zero"] = {"type": "play", "prompt": "You have no balance due.", "next": "end"}
            n["confirm"] = {"type": "menu", "confirm": True, "prompt": "Press 1 to pay {balance} dollars on the card on file, 2 to cancel.",
                            "branches": {"1": "pay_api", "2": "closed_bye" if "hours_routing" in f else "bye"}, "invalid": "agent"}
            n["pay_api"] = {"type": "api", "op": "payments.charge", "idempotency": True,
                            "next": "note_api" if "crm_note" in f else "thanks", "on_error": "agent"}
            if "crm_note" in f:
                n["note_api"] = {"type": "api", "op": "crm.note", "next": "thanks", "on_error": "thanks"}
            n["thanks"] = {"type": "play", "prompt": "Thank you. Your payment was received.", "next": "end"}
            if "hours_routing" not in f:
                n["bye"] = {"type": "play", "prompt": "No payment was taken. Goodbye.", "next": "end"}
    n["agent"] = {"type": "transfer", "queue": "support", "context": ["account", "name", "balance"]}
    n["end"] = {"type": "end"}
    return {"start": "welcome", "features": sorted(f), "nodes": n}


def _targets(node: dict[str, Any]) -> list[str]:
    out = [node[k] for k in ("next", "on_error", "on_empty", "invalid") if isinstance(node.get(k), str)]
    out += [v for v in (node.get("branches") or {}).values() if isinstance(v, str)]
    return out


def validate_shape(flow: Any) -> None:
    if not isinstance(flow, dict) or not isinstance(flow.get("nodes"), dict) or not isinstance(flow.get("start"), str):
        raise ValueError("flow needs 'start' and 'nodes'")
    if not 0 < len(flow["nodes"]) <= MAX_NODES:
        raise ValueError(f"flow needs 1 to {MAX_NODES} nodes")
    for k, v in flow["nodes"].items():
        if not isinstance(v, dict) or v.get("type") not in {"play", "collect", "menu", "condition", "api", "transfer", "end"}:
            raise ValueError(f"node {k}: unknown type")
        if v.get("branches") is not None and not isinstance(v["branches"], dict):
            raise ValueError(f"node {k}: branches must be an object")


def lint(flow: dict[str, Any]) -> list[dict[str, str]]:
    validate_shape(flow)
    nodes = flow["nodes"]
    out: list[dict[str, str]] = []

    def add(code: str, node: str, msg: str, sev: str = "error") -> None:
        out.append({"code": code, "node": node, "severity": sev, "message": msg})

    if flow["start"] not in nodes:
        add("dangling_target", flow["start"], "start node does not exist")
    preds: dict[str, list[str]] = {k: [] for k in nodes}
    for k, v in nodes.items():
        for t in _targets(v):
            if t not in nodes:
                add("dangling_target", k, f"points to missing node '{t}'")
            else:
                preds[t].append(k)
    seen, stack = set(), [flow["start"]]
    while stack:
        x = stack.pop()
        if x in seen or x not in nodes:
            continue
        seen.add(x)
        stack += _targets(nodes[x])
    for k in nodes:
        if k not in seen:
            add("unreachable_node", k, "no path from the start reaches this node", "warn")
    live = {k for k, v in nodes.items() if v["type"] in TERMINAL}
    changed = True
    while changed:
        changed = False
        for k, v in nodes.items():
            if k not in live and any(t in live for t in _targets(v)):
                live.add(k)
                changed = True
    for k in nodes:
        if k in seen and k not in live:
            add("no_terminal_path", k, "a caller reaching this node can never leave the flow")
    if not any(v["type"] == "transfer" for v in nodes.values()):
        add("no_agent_fallback", "-", "there is no transfer-to-agent node for callers the flow cannot serve")
    for k, v in nodes.items():
        if v["type"] == "api":
            if not v.get("on_error"):
                add("api_no_error_branch", k, f"{v.get('op')} has no on_error branch: an API failure would strand the caller")
            if v.get("op") == "payments.charge":
                if not v.get("idempotency"):
                    add("payment_no_idempotency", k, "payment call without an idempotency key can charge twice when a retry follows a timeout")
                if not all(nodes[p].get("confirm") for p in preds[k]):
                    add("payment_no_confirm", k, "no confirmation menu directly before the charge")
        if v["type"] == "menu" and not v.get("invalid"):
            add("menu_no_invalid", k, "menu has no branch for an invalid key")
    return out
