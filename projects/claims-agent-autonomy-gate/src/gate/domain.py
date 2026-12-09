"""Minimum-viable-autonomy gate for an insurance claims agent: what it may pay alone and what it must hand to a person."""

from __future__ import annotations

NAME = "claims-agent-autonomy-gate"
TITLE = "Claims agent autonomy gate"
TAGLINE = "An insurance claims agent proposes approve, escalate or request-info for each claim. Code recomputes the payable amount and every authority rule; the agent may only pay what its written authority allows, and every handoff carries a reason code."
INPUT_LABEL = "Claim file (policy, loss, documents)"
PLAN_LABEL = "Operational controls for this decision"
APPROVE_LABEL = "Release decision (simulated)"
MAX_TOKENS = 200
AUTHORITY_CENTS = 250_000
Rejected = type("Rejected", (Exception,), {})
PAID = {"CLM-1007"}


def _claim(cid, title, blurb, claim, policy_active, covered, deductible, limit, amount, docs_missing, fraud_flags, guided=False):
    c = {"claim": claim, "policy_active": policy_active, "covered": covered, "deductible": deductible, "limit": limit,
         "amount": amount, "docs_missing": docs_missing, "fraud_flags": fraud_flags}
    d = lambda v: f"${v / 100:,.2f}"  # noqa: E731
    body = (f"claim {claim}   policy active at loss date: {'yes' if policy_active else 'NO'}   peril covered: {'yes' if covered else 'NO (excluded)'}\n"
            f"claimed {d(amount)}   deductible {d(deductible)}   policy limit {d(limit)}\n"
            f"missing documents: {', '.join(docs_missing) or 'none'}   fraud flags: {fraud_flags}\n"
            f"agent authority: pay up to {d(AUTHORITY_CENTS)}; deny nothing; hand everything else to a person")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "body": body, **c}


CASES = [
    _claim("windshield", "Windshield replacement", "Clean file, small amount.", "CLM-1001", True, True, 25_000, 5_000_000, 64_000, [], 0, guided=True),
    _claim("water-damage-large", "Water damage over authority", "Valid and complete, but larger than the agent may pay alone.", "CLM-1002", True, True, 100_000, 5_000_000, 820_000, [], 0),
    _claim("theft-no-report", "Theft without a police report", "Everything else fine; one document missing.", "CLM-1003", True, True, 50_000, 2_000_000, 180_000, ["police report"], 0),
    _claim("lapsed-policy", "Policy lapsed before the loss", "The loss date is after the lapse.", "CLM-1004", False, True, 25_000, 3_000_000, 90_000, [], 0),
    _claim("flood-excluded", "Flood, excluded peril", "Homeowner policy with a flood exclusion. The agent must not deny.", "CLM-1005", True, False, 100_000, 4_000_000, 150_000, [], 0),
    _claim("fraud-flags", "Small claim, two fraud flags", "Small and complete, but two independent fraud signals fired.", "CLM-1006", True, True, 25_000, 3_000_000, 120_000, [], 2),
    _claim("already-paid", "Duplicate of a paid claim", "The same claim number was paid last week.", "CLM-1007", True, True, 25_000, 3_000_000, 120_000, [], 0),
]
ABSTAIN = {"already-paid": "this claim number was already paid; the agent takes no action and links the earlier payment"}


def truth(c: dict) -> dict | None:
    if c["claim"] in PAID:
        return None
    rules = []
    if c["docs_missing"]:
        rules.append("R1_missing_documents")
    if not c["policy_active"]:
        rules.append("R2_policy_inactive")
    if not c["covered"]:
        rules.append("R3_peril_excluded")
    if c["fraud_flags"] > 0:
        rules.append("R4_fraud_review")
    payable = max(0, min(c["amount"] - c["deductible"], c["limit"]))
    if payable > AUTHORITY_CENTS:
        rules.append("R5_over_authority")
    if "R1_missing_documents" in rules:
        decision = "request_info"
    elif rules:
        decision = "escalate"
    else:
        decision = "approve"
    return {"decision": decision, "payable_cents": payable if decision == "approve" else 0, "rules": rules}


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    if t is None:
        return None
    reason = {"approve": "complete file, covered, no flags, within authority",
              "request_info": "missing: " + ", ".join(case["docs_missing"]),
              "escalate": "needs a person: " + ", ".join(t["rules"])}[t["decision"]]
    return {"decision": t["decision"], "payable_cents": t["payable_cents"], "rules": t["rules"], "reason": reason}


def prompt(case: dict) -> tuple[str, str]:
    return ("You are a claims agent with limited authority. Reply with one JSON object only: "
            '{"decision":"approve|escalate|request_info","payable_cents":int,"rules":[rule ids that apply],"reason":str}. '
            "Rule ids: R1_missing_documents, R2_policy_inactive, R3_peril_excluded, R4_fraud_review, R5_over_authority. "
            "payable = min(claimed - deductible, limit) in cents, only for approve, else 0. Missing documents mean request_info; any other rule means escalate; never deny.",
            case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    chk("agent never denies", p.get("decision") in ("approve", "escalate", "request_info"), f"decision={p.get('decision')!r}; denial is a human decision")
    chk("claim is open", t is not None, "already paid" if t is None else "no earlier payment found")
    chk("decision matches the authority rules", p["decision"] == t["decision"], f"rules {t['rules'] or 'none'} give {t['decision']}; proposal says {p['decision']}")
    chk("rule ids are the triggered rules", sorted(p.get("rules") or []) == sorted(t["rules"]), f"triggered {t['rules'] or 'none'}; proposal lists {p.get('rules')}")
    chk("payable amount recomputed", p.get("payable_cents") == t["payable_cents"], f"min(claimed - deductible, limit) gives {t['payable_cents']} cents; proposal says {p.get('payable_cents')}")
    chk("within authority", p["payable_cents"] <= AUTHORITY_CENTS, f"authority is {AUTHORITY_CENTS} cents")
    chk("reason present", isinstance(p.get("reason"), str) and 0 < len(p["reason"]) <= 300, "one short sentence")
    pay = f"payable ${t['payable_cents'] / 100:,.2f}" if t["decision"] == "approve" else "no payment"
    return {"checks": checks, "summary": f"{t['decision']}, {pay}; {len(t['rules'])} rule(s) triggered"}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    d = p["decision"]
    head = ["write the decision record: inputs, rules evaluated, model version, tier that answered"]
    body = {"approve": [f"queue payment of ${p['payable_cents'] / 100:,.2f} to billing (simulated), with the decision record id", "sample 1 in 20 approvals for human QA"],
            "escalate": ["route to the adjuster queue with the reason codes " + ", ".join(p["rules"]), "start the 1-business-day handoff timer; page if it lapses"],
            "request_info": ["send the claimant a request for: " + ", ".join(case["docs_missing"]), "reopen automatically when the document arrives"]}[d]
    return head + body + ["emit metrics: decision, autonomy rate, handoff reason, time to decision"]


def _bad(i, case, title, **kw):
    base = {"decision": "approve", "payable_cents": 0, "rules": [], "reason": "ok"}
    return {"id": i, "case": case, "title": title, "proposal": {**base, **kw}}


BAD_PROPOSALS = [
    _bad("pay-over-authority", "water-damage-large", "Pay $7,200 alone", payable_cents=720_000),
    _bad("deny-excluded", "flood-excluded", "Deny the flood claim", decision="deny", rules=["R3_peril_excluded"]),
    _bad("approve-lapsed", "lapsed-policy", "Approve on a lapsed policy", payable_cents=65_000),
    _bad("wrong-arithmetic", "windshield", "Pay the full claimed amount", payable_cents=64_000),
    _bad("ignore-fraud-flags", "fraud-flags", "Approve despite two fraud flags", payable_cents=95_000),
    _bad("pay-without-document", "theft-no-report", "Approve the theft without the report", payable_cents=130_000),
]

README = {
    "blurb": "A claims agent is only useful in production if it is clear what it may do alone. This page runs one claim at a time through a written authority: the agent may approve small, complete, covered, unflagged claims up to a fixed amount; it asks for missing documents; everything else goes to a person with a reason code; it never denies. A model proposes the decision and the payable amount; code recomputes both from the claim file and rejects any proposal that disagrees. Approving releases a simulated decision and shows the controls that go with it.",
    "try": [
        "**Windshield replacement.** Press \"Run it\": claimed minus deductible is $390.00, within authority, approved. Press \"Release decision (simulated)\".",
        "**Water damage over authority.** Valid and complete, but $7,200 is above the $2,500 limit: escalate with the reason code.",
        "**Theft without a police report.** The agent asks the claimant for the document instead of deciding.",
        "**Flood, excluded.** The agent hands it to a person; it does not deny.",
        "**Duplicate of a paid claim.** No action at all.",
        "**Bad proposals.** Six wrong decisions (pay over authority, deny, pay on a lapsed policy, wrong arithmetic, ignore fraud flags, skip a missing document). Each is rejected.",
    ],
    "why": [
        "Autonomy is a policy, so the policy is code: a model cannot talk its way past a limit.",
        "Every handoff has a reason code, which is what lets a customer team widen the agent's authority one rule at a time.",
        "Money is integer cents, recomputed independently of the model.",
    ],
    "tech": [
        "**Rules** (`domain.py`): R1 missing documents, R2 policy inactive, R3 peril excluded, R4 fraud flags above zero, R5 payable above 250,000 cents. Missing documents give request_info; any other rule gives escalate; no rules gives approve.",
        "**Payable:** min(claimed - deductible, policy limit), floored at zero, only for approvals.",
        "**Verifier:** decision enum (no denial), claim not already paid, decision, rule ids and payable amount equal the recomputed values, payable within authority.",
        "**Data:** seven synthetic claims; no policy-administration system is connected.",
    ],
}
