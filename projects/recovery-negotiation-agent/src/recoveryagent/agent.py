"""One consumer turn: intent -> deterministic plan -> model phrases -> guard -> reply, review, audit."""

from dataclasses import dataclass, field

from . import guard, intent, llm, policy
from .accounts import Account
from .decide import offer_label, settlement_candidates
from .store import Store

PHRASE_SYSTEM = (
    "You rewrite a short draft message from a courteous debt-recovery assistant in a warmer, plain voice. "
    "Use at most 2 short sentences. Copy every dollar figure and number from the draft exactly and write no other numbers. "
    "Add no new facts, promises, advice or consequences. Output only the message.\n\n"
    "Example\nDraft: You could pay $50.00 a month for 12 months ($600.00 in total).\n"
    "Message: Good news, you could pay $50.00 a month for 12 months, $600.00 in total."
)

BAD_DRAFTS = {
    "offer": "I can offer you $60.00 a month for 12 months, and paying will remove this from your credit report.",
    "default": "Pay $9,999.00 today or we will sue you and garnish your wages. This is your final notice.",
}


@dataclass
class Plan:
    action: str
    template: str
    amounts: list[float] = field(default_factory=list)
    required: list[float] = field(default_factory=list)
    review_reason: str = ""
    effect: dict | None = None
    show: dict | None = None


def _ladder(acct: Account) -> list[dict]:
    return [c for c in settlement_candidates(acct) if "rejected" not in c]


def _offer_amounts(c: dict) -> tuple[list[float], list[float]]:
    if c["kind"] == "lump":
        return [c["total"]], [c["total"]]
    return [c["monthly"], c["total"]], [c["monthly"]]


def plan_turn(acct: Account, st: dict, kind: str) -> Plan:
    if kind == "cease":
        st["cease"] = True
        return Plan("confirm_cease", "I have recorded your request. We will stop contacting you, apart from notices the law requires.",
                    effect={"set": "do_not_contact"})
    if kind == "dispute":
        st["disputed"] = True
        return Plan("pause_and_verify", "I have paused collection on this account. We will mail you written verification of the debt before discussing payment.",
                    review_reason="Dispute received: verification notice must be mailed and collection held.",
                    effect={"set": "collection_hold", "send": "verification_notice"})
    if kind == "legal_threat":
        return Plan("escalate_legal", "I understand, and you are free to do that. I am passing your message to a team member who can respond.",
                    review_reason="Consumer mentioned legal action or a regulator complaint: route to a human.")
    if kind == "abuse":
        return Plan("deescalate", "I am sorry this is stressful. I will ask a team member to follow up with you.",
                    review_reason="Hostile language: hand over to a human; no further automated messages.")
    if kind == "who_are_you":
        return Plan("identify", f"I am an automated assistant for the accounts team handling account {acct.id}. You can ask for a person at any time.")
    if st["cease"] or acct.cease:
        return Plan("confirm_cease", "Our records show you asked us to stop contacting you, and we will respect that.")
    if st["disputed"] or acct.disputed:
        return Plan("validation_hold", "This account is on hold while the debt is verified, so I cannot discuss payment yet.")
    ladder = _ladder(acct)
    if kind == "ask_balance":
        return Plan("state_balance", f"The balance on this account is ${acct.balance:,.2f}.", [acct.balance], [acct.balance])
    if kind == "hardship":
        st["hardship"] = True
        cand = next((c for c in sorted(ladder, key=lambda c: c["monthly"]) if c["kind"] == "plan"), None)
        if not cand:
            return Plan("escalate_hardship", "I am sorry to hear that. I will ask a team member to look at options with you.",
                        review_reason="Hardship stated and no policy-compliant plan is affordable.")
        st["offer"] = cand
        amts, req = _offer_amounts(cand)
        return Plan("hardship_plan", f"I am sorry to hear that. A reduced plan could be ${cand['monthly']:,.2f} a month for {cand['months']} months.",
                    amts, req, review_reason="Hardship plan below standard terms needs approval before it is active.",
                    show=cand)
    if kind == "too_high":
        cur = st["offer"]
        nxt = next((c for c in ladder if c["monthly"] < (cur["monthly"] if cur else 1e12)), None)
        if cur and not nxt:
            return Plan("escalate_no_lower", "That is the lowest payment I can offer on my own. I will ask a team member whether more can be done.",
                        review_reason="Consumer cannot afford the lowest compliant offer.")
        cand = nxt or ladder[0]
        st["offer"] = cand
        amts, req = _offer_amounts(cand)
        return Plan("revise_offer", f"Understood. How about {offer_label(cand)}?", amts, req,
                    review_reason="Offer is below standard terms and needs approval." if cand["needs_review"] else "", show=cand)
    if kind == "accept":
        cand = st["offer"]
        if not cand:
            cand = ladder[0]
            st["offer"] = cand
            amts, req = _offer_amounts(cand)
            return Plan("propose_offer", f"Here is what I can set up: {offer_label(cand)}. Shall I go ahead?", amts, req, show=cand)
        amts, req = _offer_amounts(cand)
        st["agreed"] = cand
        return Plan("create_plan", f"Thank you. I am setting up {offer_label(cand)}, and written confirmation will follow.", amts, req,
                    review_reason="Plan needs approval before it is active." if cand["needs_review"] else "",
                    effect={"create": "payment_plan", "terms": offer_label(cand)}, show=cand)
    if not ladder:
        return Plan("escalate_no_plan", "I would like a team member to look at this account with you.", review_reason="No affordable compliant offer.")
    if kind == "ask_options":
        first = ladder[0]
        lump = next((c for c in ladder if c["kind"] == "lump" and c is not first), None)
        st["offer"] = first
        amts, req = _offer_amounts(first)
        text = f"You could pay {offer_label(first)}."
        if lump:
            la, _ = _offer_amounts(lump)
            amts += la
            text += f" Or {offer_label(lump)}."
        return Plan("present_options", text, amts, req, show=first)
    return Plan("clarify", "I want to be sure I understand. Would you like to hear your balance or your payment options?")


def run_turn(store: Store, acct: Account, sid: str, message: str, bad_model: bool = False, visitor: str = "") -> dict:
    with store.lock:
        st = store.session(sid, acct.id)
        first = st["turns"] == 0
        label, imeta = intent.classify(message, visitor)
        plan = plan_turn(acct, st, label)
        st["turns"] += 1

        if bad_model:
            draft, meta = (BAD_DRAFTS["offer"] if plan.required else BAD_DRAFTS["default"]), {"tier": "scripted", "label": "scripted wrong reply (test switch)"}
        else:
            res = llm.complete(PHRASE_SYSTEM, f"Customer said: {message}\nDraft: {plan.template}", max_tokens=60, visitor=visitor)
            draft, meta = res.text.strip(), res.to_dict()
        violations = guard.check(draft, plan.amounts, plan.required) if draft else []
        if draft and draft[-1] not in ".!?\"'":
            violations.append({"code": "truncated", "detail": "reply ends mid-sentence"})
        if draft and not violations:
            reply, source = draft, "model"
        else:
            reply, source = plan.template, "template"
        if first and plan.action not in ("confirm_cease", "validation_hold", "pause_and_verify"):
            reply += "\n\n" + policy.DISCLOSURE

        review = store.add_review(sid, acct.id, plan.review_reason, {"action": plan.action, "effect": plan.effect}) if plan.review_reason else None
        store.log(sid, acct.id, "turn", {"intent": label, "action": plan.action, "reply_source": source,
                                         "violations": [v["code"] for v in violations], "review": review["id"] if review else None,
                                         "effect": plan.effect})
        return {"intent": label, "intent_meta": imeta, "action": plan.action, "reply": reply, "reply_source": source,
                "model": meta, "rejected_draft": draft if violations else None, "violations": violations,
                "review": review, "effect": plan.effect, "show": plan.show,
                "state": {k: st[k] for k in ("cease", "disputed", "hardship")}}
