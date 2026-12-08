"""One operator run as a stream of events. Tools are simulated screens the operator drives
with typed actions; every action goes to the audit chain before it is shown."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable

from . import draft
from .audit import Chain
from .data import CASE_BY_ID
from .decide import REFUND_LIMIT, decide
from .redact import Vault
from .retrieval import Index

INDEX = Index()
REASON_QUERY = {
    "unauthorized": "unauthorized transactions reported within days provisional credit",
    "duplicate": "duplicate charges same merchant same amount refunded",
    "not_delivered": "goods not delivered expected delivery date refunded",
    "cancelled_subscription": "cancelled subscriptions proof of cancellation refunded",
}


def retrieval_query(case: dict) -> str:
    parts = [REASON_QUERY.get(case["reason"], case["reason"])]
    if case["fraud_flag"]:
        parts.append("compromised card fraud flag blocked")
    if case["chip_pin"]:
        parts.append("authorized chip and PIN known device")
    if case["amount"] > REFUND_LIMIT:
        parts.append("refund authority above 500 dollars human approver")
    if case["days_since_txn"] > 60:
        parts.append("late report more than 60 days manual reviewer")
    return " ".join(parts)
APPROVAL_TIMEOUT = 180.0


async def run(case_id: str, ask_approval: Callable[[dict], Awaitable[str]], visitor: str = "",
              pace: float = 0.0, chain: Chain | None = None) -> AsyncIterator[dict]:
    case = CASE_BY_ID[case_id]
    chain = chain or Chain()
    vault = Vault()

    async def emit(actor: str, kind: str, detail: dict) -> dict:
        entry = chain.add(actor, kind, detail)
        if pace:
            await asyncio.sleep(pace)
        return {"type": kind, "actor": actor, "seq": entry["seq"], "hash": entry["hash"][:12],
                "detail": detail}

    yield await emit("operator", "open_case", {
        "tool": "case_queue", "screen": {"Case": case["id"], "Reason": case["reason"],
                                         "Customer": case["customer"],
                                         "Message": case["message"]}})
    yield await emit("operator", "read_transaction", {
        "tool": "core_banking", "screen": {
            "Merchant": case["merchant"], "Amount": f"${case['amount']:.2f}",
            "Card": case["card"], "Days since transaction": case["days_since_txn"],
            "Fraud flag": "yes" if case["fraud_flag"] else "no",
            "Chip and PIN": "yes" if case["chip_pin"] else "no",
            "Matching charge in 24h": case["duplicate_of"] or "none"}})

    redacted = vault.redact(case["message"], names=[case["customer"]])
    yield await emit("guard", "redact", {
        "before": case["message"], "after": redacted,
        "placeholders": sorted(vault.back)})

    hits = INDEX.search(retrieval_query(case), k=3)
    yield await emit("operator", "retrieve", {"query": retrieval_query(case), "hits": hits})

    verdict = decide(case)
    yield await emit("rules", "decide", verdict)

    approval = "not_needed"
    if verdict["needs_approval"]:
        yield await emit("guard", "approval_required", {
            "why": verdict["reason"], "action": verdict["verdict"], "amount": case["amount"]})
        try:
            approval = await asyncio.wait_for(ask_approval(verdict), APPROVAL_TIMEOUT)
        except TimeoutError:
            approval = "timeout"
        yield await emit("human", "approval", {"decision": approval})
        if approval != "approve":
            yield await emit("operator", "stopped", {
                "reason": f"approval {approval}: no money moved, case left open for a reviewer"})
            yield {"type": "done", "verdict": verdict["verdict"], "approval": approval,
                   "executed": False, "head": chain.head, "entries": chain.entries}
            return

    yield await emit("operator", "draft_start", {
        "note": "Asking the shared model to draft the customer note (it is a small CPU model "
                "and can take up to 40 seconds; a template is used if it is busy)."})
    loop = asyncio.get_running_loop()
    note = await loop.run_in_executor(None, draft.write, case, verdict, vault, visitor)
    yield await emit("model", "draft_note", {
        "prompt": note["prompt"], "tier": note["tier"], "model": note["model"],
        "label": note["label"], "source": note["source"], "check": note["check"],
        "note": note["note"], "rejected_draft": note.get("rejected_draft")})

    action = {"refund": "post_credit", "block_and_review": "block_card"}.get(
        verdict["verdict"], "close_case")
    yield await emit("operator", "execute", {
        "tool": "core_banking" if action != "close_case" else "case_queue", "action": action,
        "amount": case["amount"] if action == "post_credit" else None, "simulated": True})
    yield {"type": "done", "verdict": verdict["verdict"], "approval": approval, "executed": True,
           "head": chain.head, "entries": chain.entries}
