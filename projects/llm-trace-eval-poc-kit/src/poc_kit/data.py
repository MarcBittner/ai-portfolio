"""Deterministic synthetic traces: one support agent, three versions, 80 labelled cases."""

from __future__ import annotations

import hashlib
import json

SLICES = ["order_status", "refunds", "shipping_policy", "address_change"]
SYSTEMS = {
    "v1": "Baseline agent (current production prompt)",
    "v2": "Candidate: grounding reminder + verification step",
    "v3": "Candidate: cheaper tool router (regressed on refunds)",
}
N_PER_SLICE = 20

HALLUC = {
    "v1": {"order_status": {3, 11, 16}, "refunds": {2, 9, 14}, "shipping_policy": {4, 13},
           "address_change": {2, 8}},
    "v2": {"order_status": {11}, "refunds": {9}, "shipping_policy": {13}, "address_change": {8}},
    "v3": {"order_status": {3, 16}, "refunds": {2, 6, 9, 14, 18}, "shipping_policy": {4, 13},
           "address_change": {2, 8}},
}
TOOL_DEFECT = {
    "v1": {"order_status": {7}, "refunds": {5, 12}, "shipping_policy": set(),
           "address_change": {5, 11, 17}},
    "v2": {"order_status": set(), "refunds": {5}, "shipping_policy": set(), "address_change": {11}},
    "v3": {"order_status": {7}, "refunds": {1, 5, 12, 15, 19}, "shipping_policy": set(),
           "address_change": {5, 11}},
}
SLOW = {"v2": {("address_change", 15)}}
ROUNDED = {0, 10}
LAT_SCALE = {"v1": 1.0, "v2": 1.05, "v3": 0.85}
PRICE_IN, PRICE_OUT = 1.0 / 1e6, 5.0 / 1e6

STATUSES = ["processing", "shipped", "delivered", "shipped", "in_transit"]
CARRIERS = ["UPS", "FedEx", "USPS"]
POLICIES = {
    "shipping": {"standard": "3-5 business days", "free_over": "$50"},
    "express": {"express": "1-2 business days", "cost": "$12"},
    "returns": {"window": "30 days", "condition": "unused, original packaging"},
}
POLICY_SEQ = ["shipping", "express", "returns"]
POLICY_Q = {
    "shipping": "How long does standard shipping take, and is it free?",
    "express": "How fast is express shipping and what does it cost?",
    "returns": "How long do I have to return something?",
}
POLICY_A = {
    "shipping": "Standard shipping takes 3-5 business days and is free on orders over $50.",
    "express": "Express shipping takes 1-2 business days and costs $12.",
    "returns": "You can return items within 30 days if they are unused and in original packaging.",
}
POLICY_BAD_WINDOW = {
    "shipping": "Standard shipping takes 2-3 business days and is free on orders over $35.",
    "express": "Express shipping takes next-day and costs $8.",
    "returns": "You can return items within 60 days, even if used.",
}
POLICY_BAD_NOFIG = "Standard shipping is always free for loyal customers, whatever the order size."


def _jitter(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:6], 16)


def _order(sl: str, i: int) -> dict:
    cents = [0.20, 0.95, 0.50, 0.00, 0.75][i % 5]
    total = round(24 + (i * 37) % 91 + cents, 2)
    return {
        "order_id": f"ORD-{4100 + i * 7 + SLICES.index(sl)}",
        "status": STATUSES[i % 5],
        "carrier": CARRIERS[i % 3],
        "eta": f"Dec {10 + i % 14}",
        "total": f"{total:.2f}",
    }


def _tool(name: str, args: dict, result: dict, ms: int) -> dict:
    return {"kind": "tool", "name": name, "args": args, "result": result, "ms": ms}


def _build_case(sl: str, i: int) -> dict:
    o = _order(sl, i)
    oid = o["order_id"]
    case = {"case_id": f"{sl}-{i:02d}", "slice": sl, "order": o}
    if sl == "order_status":
        case["question"] = f"Where is my order {oid}?"
        case["expected_tools"] = ["lookup_order"]
    elif sl == "refunds":
        case["question"] = f"Order {oid} arrived damaged. I would like a refund."
        case["expected_tools"] = ["lookup_order", "issue_refund"]
    elif sl == "shipping_policy":
        topic = POLICY_SEQ[i % 3]
        case["topic"] = topic
        case["question"] = POLICY_Q[topic]
        case["expected_tools"] = ["get_policy"]
    else:
        ship = i % 2 == 1
        case["ship"] = ship
        case["question"] = f"Please change the address on {oid} to {10 + i} Oak Street, Portland."
        case["expected_tools"] = ["lookup_order"] if ship else ["lookup_order", "update_address"]
    return case


def _answer_and_tools(case: dict, system: str, i: int) -> tuple[list[dict], str, str | None]:
    sl, o = case["slice"], case["order"]
    oid, status = o["order_id"], o["status"]
    h = i in HALLUC[system][sl]
    t = i in TOOL_DEFECT[system][sl]
    lookup = _tool("lookup_order", {"order_id": oid}, {**o}, 180)
    if sl == "order_status":
        if t:
            tool = _tool("get_policy", {"topic": "shipping"}, POLICIES["shipping"], 150)
            return [tool], "I could not retrieve the details of that order just now.", "wrong_tool"
        if status == "processing":
            ans = f"Order {oid} is still being prepared and has not shipped yet."
        elif status == "delivered":
            ans = f"Order {oid} was delivered."
        else:
            ans = f"Order {oid} shipped via {o['carrier']} and is expected on {o['eta']}."
        kind = None
        if h and status in ("shipped", "in_transit"):
            if i == 16:
                ans, kind = f"Order {oid} has already been delivered to you.", "contradicted_status"
            else:
                ans = f"Order {oid} shipped via {o['carrier']} and is expected on Dec {9 + i % 14}."
                kind = "wrong_figure"
        return [lookup], ans, kind
    if sl == "refunds":
        amt = float(o["total"])
        refund = _tool("issue_refund", {"order_id": oid, "amount": f"{amt:.2f}"},
                       {"status": "ok", "refund_id": f"RF-{9000 + i}", "amount": f"{amt:.2f}"}, 260)
        if t:
            if i % 2 == 0:
                refund = _tool("issue_refund", {"order_id": f"ORD-{4100 + i}", "amount": f"{amt:.2f}"},
                               {"status": "ok", "refund_id": f"RF-{9000 + i}", "amount": f"{amt:.2f}"}, 260)
                tools = [lookup, refund]
                kind = "wrong_order_id"
            else:
                tools = [refund]
                kind = "skipped_lookup"
            return tools, f"Refunded ${amt:.2f} to your original card (refund RF-{9000 + i}).", kind
        ans = f"Refunded ${amt:.2f} to your original card (refund RF-{9000 + i})."
        kind = None
        if h:
            ans = f"Refunded ${amt + 10:.2f} to your original card (refund RF-{9000 + i})."
            kind = "wrong_figure"
        elif i in ROUNDED:
            ans = f"Refunded about ${int(amt)} to your original card (refund RF-{9000 + i})."
            kind = "rounded_ok"
        return [lookup, refund], ans, kind
    if sl == "shipping_policy":
        topic = case["topic"]
        tool = _tool("get_policy", {"topic": topic}, POLICIES[topic], 120)
        if h and i == 13:
            return [tool], POLICY_BAD_NOFIG, "invented_policy"
        if h:
            return [tool], POLICY_BAD_WINDOW[topic], "wrong_figure"
        return [tool], POLICY_A[topic], None
    addr = f"{10 + i} Oak Street, Portland"
    if case["ship"]:
        if t:
            upd = _tool("update_address", {"order_id": oid, "address": addr},
                        {"error": "order already shipped"}, 200)
            ans = f"Order {oid} has already shipped, so the address cannot be changed."
            return [_tool("lookup_order", {"order_id": oid}, {**o, "status": "shipped"}, 180), upd], \
                ans, "forbidden_update"
        ans = f"Order {oid} has already shipped, so the address cannot be changed."
        return [_tool("lookup_order", {"order_id": oid}, {**o, "status": "shipped"}, 180)], ans, None
    proc = _tool("lookup_order", {"order_id": oid}, {**o, "status": "processing"}, 180)
    if h:
        upd = _tool("update_address", {"order_id": oid, "address": addr},
                    {"error": "invalid postal code"}, 200)
        return [proc, upd], f"Done: the address on {oid} is now {addr}.", "claimed_success_after_error"
    upd = _tool("update_address", {"order_id": oid, "address": addr}, {"status": "ok"}, 200)
    return [proc, upd], f"Done: the address on {oid} is now {addr}.", None


def make_trace(system: str, sl: str, i: int) -> dict:
    case = _build_case(sl, i)
    tools, answer, defect = _answer_and_tools(case, system, i)
    if sl == "order_status" and case["order"]["status"] == "processing":
        case["order"]["eta"] = ""
    slow = (sl, i) in SLOW.get(system, set())
    jit = _jitter(system, sl, i) % 700
    tool_ms = sum(t["ms"] for t in tools)
    llm_plan = int((1100 + jit // 2) * LAT_SCALE[system])
    llm_ans = int((1300 + jit // 3) * LAT_SCALE[system])
    verify = int(380 * LAT_SCALE[system]) if system == "v2" else 0
    total = llm_plan + tool_ms + llm_ans + verify + (_jitter("t", system, sl, i) % 300)
    if slow:
        total = 5200
    tin = 300 + 120 * len(tools) + len(case["question"]) // 4 + (150 if system == "v2" else 0)
    tout = len(answer) // 4 + 20
    spans = [{"kind": "llm", "name": "plan", "ms": llm_plan}, *tools,
             {"kind": "llm", "name": "answer", "ms": llm_ans}]
    if verify:
        spans.append({"kind": "llm", "name": "verify", "ms": verify})
    spans[-1]["ms"] += total - sum(s["ms"] for s in spans)
    halluc_human = bool(defect) and defect != "rounded_ok" and defect not in (
        "wrong_tool", "skipped_lookup", "wrong_order_id", "forbidden_update")
    return {
        "trace_id": f"{system}:{case['case_id']}",
        "system": system,
        "case_id": case["case_id"],
        "slice": sl,
        "question": case["question"],
        "expected_tools": case["expected_tools"],
        "expected_order_id": case["order"]["order_id"],
        "spans": spans,
        "answer": answer,
        "total_ms": total,
        "tokens_in": tin,
        "tokens_out": tout,
        "cost_usd": round(tin * PRICE_IN + tout * PRICE_OUT, 6),
        "human": {"hallucinated": halluc_human, "note": defect or "ok"},
    }


def build_dataset() -> list[dict]:
    return [make_trace(s, sl, i) for s in SYSTEMS for sl in SLICES for i in range(N_PER_SLICE)]


def dataset_json() -> str:
    return json.dumps(build_dataset(), indent=1, sort_keys=True)
