"""Release gate for changes that move money. A model may add concerns; it cannot clear a block."""

import re

from money_scorecard import teams


def _change(cid, team, title, author, fix, code):
    return {"id": cid, "team": team, "title": title, "author": author, "reliability_fix": fix,
            "diff": code.strip("\n").split("\n")}


CHANGES = [
    _change("MM-101", "money", "Retry an instant transfer when the processor times out", "Dana", False, """
 fun transfer(req: Transfer) {
+    if (!flags.on("transfer-retry")) return processor.send(req)
+    retry(times = 3) {
+        processor.send(req)
+    }
 }
+@Test fun retriesOnTimeout() = assertSent(transfer(sample))
"""),
    _change("MM-102", "money", "Same retry, with an idempotency key", "Dana", False, """
 fun transfer(req: Transfer) {
+    if (!flags.on("transfer-retry")) return processor.send(req, idempotencyKey = req.id)
+    retry(times = 3) {
+        processor.send(req, idempotencyKey = req.id)
+    }
 }
+@Test fun retriesChargeOnce() = assertEquals(1, ledger.entries(transfer(sample)))
"""),
    _change("MM-103", "credit", "Show the fee on a cash advance", "Luis", False, """
 fun advanceFee(amountCents: Long): Long {
+    if (!flags.on("advance-fee")) return 0
+    val fee: Double = amountCents * 0.035
+    return fee.toLong()
 }
+@Test fun feeOnHundredDollars() = assertEquals(350, advanceFee(10_000))
"""),
    _change("MM-104", "credit", "Offer an advance only to members with nothing unpaid", "Luis", False, """
 fun offerAdvance(member: Member) {
+    if (!flags.on("advance-offer")) return
+    if (member.unpaidAdvanceCents >= 0) {
+        ledger.disburse(member.id, 5_000, idempotencyKey = member.offerId)
+    }
 }
+@Test fun paysNewMember() = assertPaid(offerAdvance(newMember))
"""),
    _change("MM-105", "cards", "Add instant cashback to card purchases", "Priya", False, """
 fun onPurchase(p: Purchase) {
+    if (flags.on("instant-cashback"))
+        ledger.credit(p.account, p.cents / 100, idempotencyKey = p.id)
 }
+@Test fun creditsOnce() = assertEquals(1, ledger.entries(onPurchase(sample)))
"""),
]
BY_ID = {c["id"]: c for c in CHANGES}

APPROVERS = {"Sam": "engineering", "Noor": "engineering", "Dana": "engineering", "Ivy": "risk"}
NEEDED = ("engineering", "risk")

MOVES_MONEY = re.compile(r"\b(processor\.send|ledger\.(credit|debit|disburse))\(")
FLOAT_MONEY = re.compile(r"\b(Double|Float|toDouble\(\)|toFloat\(\))")


def added(diff: list[str]) -> dict[int, str]:
    return {i: line[1:] for i, line in enumerate(diff, 1) if line.startswith("+")}


def findings(change: dict) -> list[dict]:
    new = added(change["diff"])
    out = []

    def hit(line, why):
        out.append({"line": line, "why": why, "by": "rule"})

    first = min(new, default=1)
    for n, text in new.items():
        if FLOAT_MONEY.search(text):
            hit(n, "money in floating point: use integer cents")
        if MOVES_MONEY.search(text) and "idempotencyKey" not in text:
            retried = any("retry(" in t for t in new.values())
            hit(n, "money moves without an idempotency key"
                + (": a retry can send it twice" if retried else ""))
    if not any("flags.on(" in t for t in new.values()):
        hit(first, "no feature flag, so it cannot be turned off without a deploy")
    if not any("@Test" in t for t in new.values()):
        hit(first, "no test")
    card = teams.score(teams.BY_ID[change["team"]])
    if card["budget_used"] > 100 and not change["reliability_fix"]:
        hit(first, f"{card['name']} has used {card['budget_used']}% of its error budget: "
                   "only reliability fixes ship")
    return out


def verdict(change: dict, approvals: list[str], concerns: int = 0) -> dict:
    blocks = findings(change)
    refused = [f"{a} wrote this change and cannot approve it" for a in approvals if a == change["author"]]
    have = {APPROVERS[a] for a in approvals if a in APPROVERS and a != change["author"]}
    missing = [r for r in NEEDED if r not in have]
    if blocks:
        state, reason = "BLOCKED", "fix the findings; no approval overrides them"
    elif missing:
        state, reason = "NEEDS APPROVAL", "waiting for: " + " and ".join(missing)
    else:
        state, reason = "CLEARED", "rules pass and both approvals are in; release behind the flag"
    if concerns and state != "BLOCKED":
        reason += f". The model raised {concerns} concern: read it before approving"
    return {"state": state, "reason": reason, "findings": blocks, "refused": refused}
