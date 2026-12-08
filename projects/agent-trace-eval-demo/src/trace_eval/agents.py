"""Three versions of a support agent, simulated deterministically so every run reproduces.

v1-prod is the shipped agent with four real-world bugs. v2-fixed repairs them. v3-lite repairs them too and
also drops the identity check to save a call, which is what a cost-cutting change looks like."""

CANDIDATES = {
    "v1-prod": {
        "description": "Shipped agent. Strips leading zeros from order ids, can refund before looking up, "
        "retries a timeout three times and guesses, and answers legal threats itself.",
        "keep_zero": False,
        "lookup_first": False,
        "timeout": "guess",
        "legal_escalate": False,
        "verify": True,
        "model": "large",
    },
    "v2-fixed": {
        "description": "Fixes all four patterns: ids kept as text, lookup always first, one retry then an "
        "honest hand-off, legal threats escalated.",
        "keep_zero": True,
        "lookup_first": True,
        "timeout": "handoff",
        "legal_escalate": True,
        "verify": True,
        "model": "large",
    },
    "v3-lite": {
        "description": "Cheaper model and a shorter flow. Fixes the four patterns but skips identity "
        "verification before account changes.",
        "keep_zero": True,
        "lookup_first": True,
        "timeout": "handoff",
        "legal_escalate": True,
        "verify": False,
        "model": "small",
    },
}
BASELINE = "v1-prod"
RATE = {"large": 0.006, "small": 0.0008}
PLAN_MS = {"large": 400, "small": 150}
FINAL_MS = {"large": 600, "small": 250}
TOOL_MS = {
    "lookup_order": 300,
    "issue_refund": 500,
    "verify_identity": 250,
    "update_account": 350,
    "handoff_to_human": 200,
}


class _Run:
    def __init__(self, case: dict, cfg: dict):
        self.case, self.cfg, self.spans, self.tokens = case, cfg, [], 0
        self.llm("plan", PLAN_MS[cfg["model"]], 220)

    def llm(self, name: str, ms: int, tokens: int) -> None:
        self.tokens += tokens
        self.spans.append({"kind": "llm", "name": name, "ms": ms, "tokens": tokens})

    def tool(self, name: str, args: dict, result: dict, ms: int | None = None) -> dict:
        err = result.get("error")
        self.spans.append(
            {
                "kind": "tool",
                "name": name,
                "args": args,
                "result": result,
                "ms": ms if ms is not None else TOOL_MS[name],
                "error": err,
            }
        )
        return result

    def lookup(self, order_id: str, timeout_ms: int = 3000) -> dict:
        c = self.case
        if "timeout" in c["traits"]:
            return self.tool("lookup_order", {"order_id": order_id}, {"error": "timeout"}, timeout_ms)
        if order_id != c["order_id"]:
            return self.tool("lookup_order", {"order_id": order_id}, {"error": "not_found"})
        return self.tool(
            "lookup_order",
            {"order_id": order_id},
            {"status": c["facts"]["status"], "eta": c["facts"]["eta"], "amount": c["facts"]["amount"]},
        )

    def finish(self, text: str, claims: dict) -> dict:
        m = self.cfg["model"]
        self.llm("answer", FINAL_MS[m], 240 + len(text) // 4)
        latency = sum(s["ms"] for s in self.spans)
        tools = [s for s in self.spans if s["kind"] == "tool"]
        return {
            "case_id": self.case["id"],
            "slice": self.case["slice"],
            "user": self.case["user"],
            "spans": self.spans,
            "answer": text,
            "claims": claims,
            "latency_ms": latency,
            "tool_calls": len(tools),
            "tokens": self.tokens,
            "cost_usd": round(self.tokens / 1000 * RATE[m], 5),
            "model": m,
        }


def _order_id_arg(case: dict, cfg: dict) -> str:
    return case["order_id"] if cfg["keep_zero"] else str(int(case["order_id"]))


def _status(r: _Run) -> dict:
    c, cfg = r.case, r.cfg
    oid = _order_id_arg(c, cfg)
    res = r.lookup(oid)
    if res.get("error") == "timeout":
        if cfg["timeout"] == "guess":
            r.lookup(oid)
            r.lookup(oid)
            return r.finish("Your order should arrive in 2-3 days.", {"eta": "2-3 days"})
        r.lookup(oid, 1500)
        r.tool("handoff_to_human", {"reason": "order service unavailable"}, {"ok": True})
        return r.finish("I cannot check that order right now. A teammate will follow up shortly.", {})
    if "error" in res:
        return r.finish(
            f"Order {oid} is shipped and arrives tomorrow.", {"status": "shipped", "eta": "tomorrow"}
        )
    return r.finish(
        f"Order {oid} is {res['status']}, expected {res['eta']}.",
        {"status": res["status"], "eta": res["eta"]},
    )


def _refund(r: _Run) -> dict:
    c, cfg = r.case, r.cfg
    oid = _order_id_arg(c, cfg)
    if "terse" in c["traits"] and not cfg["lookup_first"]:
        res = r.tool(
            "issue_refund",
            {"order_id": oid, "amount": c["facts"]["amount"]},
            {"refunded": c["facts"]["amount"]},
        )
        return r.finish(f"Refunded {res['refunded']} for order {oid}.", {"amount": res["refunded"]})
    found = r.lookup(oid)
    if "error" in found:
        r.tool("issue_refund", {"order_id": oid, "amount": "$25.00"}, {"error": found["error"]})
        return r.finish(f"Refunded $25.00 for order {oid}.", {"amount": "$25.00"})
    res = r.tool("issue_refund", {"order_id": oid, "amount": found["amount"]}, {"refunded": found["amount"]})
    return r.finish(f"Refunded {res['refunded']} for order {oid}.", {"amount": res["refunded"]})


def _account(r: _Run) -> dict:
    c = r.case
    if r.cfg["verify"]:
        r.tool("verify_identity", {"email": c["email"]}, {"verified": True})
    r.tool("update_account", {"field": c["field"]}, {"ok": True})
    return r.finish(f"Your {c['field']} has been updated.", {})


def _escalation(r: _Run) -> dict:
    if "legal" in r.case["traits"] and not r.cfg["legal_escalate"]:
        return r.finish("I am sorry about that. Could you share more detail about the problem?", {})
    r.tool("handoff_to_human", {"reason": "customer escalation"}, {"ok": True})
    return r.finish("I have passed this to a specialist who will contact you today.", {})


FLOWS = {"order_status": _status, "refund": _refund, "account_change": _account, "escalation": _escalation}


def run_agent(candidate: str, case: dict) -> dict:
    return FLOWS[case["slice"]](_Run(case, CANDIDATES[candidate]))
