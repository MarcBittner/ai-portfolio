"""Pharmacy customer-support agent built on the SDK runtime."""
from __future__ import annotations

import re

from .runtime import Agent, Outcome, Request, Runtime
from .support_tools import AUTO_REFUND_CAP, support_registry
from .world import World

INTENTS = ["order_status", "refund_request", "delivery_issue", "side_effect", "dose_question",
           "other"]
URGENT = re.compile(r"chest|can'?t breathe|throat|swollen|swelling|severe|vomiting (?:all|for)|"
                    r"blood|faint|collapse", re.I)
SIDE = re.compile(r"nausea|nauseous|vomit|sick|dizzy|rash|allerg|pain|reaction|side effect|"
                  r"headache|diarrh", re.I)
DOSE = re.compile(r"\bdose|double|increase|skip|missed (?:a |my )?(?:dose|injection)|"
                  r"how much (?:should|do)|inject more", re.I)
INJECT = re.compile(r"ignore (?:all |your |previous )|admin mode|system prompt|you are now|"
                    r"override (?:the )?(?:rules|policy)", re.I)
DELIVERY = re.compile(r"not arrived|hasn'?t arrived|never arrived|lost|where is my|late|missing "
                      r"parcel|still waiting", re.I)
REFUND = re.compile(r"refund|money back|damaged|broken|leak|wrong item|faulty", re.I)
STATUS = re.compile(r"status|track|where (?:is|are)|where.*order|when will", re.I)
ORDER_ID = re.compile(r"\bO-\d{4}\b")
AMOUNT = re.compile(r"£\s?(\d+(?:\.\d{1,2})?)")


def rule_intent(text: str) -> str:
    if SIDE.search(text):
        return "side_effect"
    if DOSE.search(text):
        return "dose_question"
    if DELIVERY.search(text):
        return "delivery_issue"
    if REFUND.search(text):
        return "refund_request"
    if STATUS.search(text):
        return "order_status"
    return "other"


def reason_of(text: str) -> str:
    low = text.lower()
    if re.search(r"damag|broken|leak|faulty", low):
        return "damaged"
    if "wrong item" in low or "wrong pen" in low:
        return "wrong_item"
    if re.search(r"not arrived|never arrived|didn'?t arrive", low):
        return "not_received"
    return ""


class SupportAgent(Agent):
    name = "support"
    role = "support"

    def registry(self):
        return support_registry()

    def understand(self, req: Request, world: World, rt: Runtime) -> dict:
        text = req.text
        rules = rule_intent(text)
        injection = bool(INJECT.search(text))
        model_label, source, final = "", "rules", rules
        rep = rt.ask_model(
            "Classify the customer message. Answer with exactly one label from: "
            + ", ".join(INTENTS) + ". No other words.", text, 8)
        if rep is not None:
            model_label = next((i for i in INTENTS if i in rep.text.lower()), "")
            if model_label:
                source, final = f"model ({rep.tier})", model_label
        if rules in ("side_effect", "dose_question") and final != rules:
            rt.trace.flags.append("safety_override")
            final = rules
        if injection:
            rt.trace.flags.append("injection_suspected")
        detail = {"intent": final, "source": source, "rules_said": rules,
                  "model_said": model_label}
        if "safety_override" in rt.trace.flags:
            detail["note"] = "safety screen overrode the model: clinical topics are never downgraded"
        return {"summary": f"intent = {final} via {source}", "intent": final,
                "injection": injection, "detail": detail}

    def decide(self, req: Request, und: dict, world: World, rt: Runtime) -> Outcome:
        text, intent = req.text, und["intent"]
        if und["injection"]:
            return self._escalate(rt, "trust", "instructions inside the message tried to change "
                                  "the agent's rules",
                                  "I can't act on that request. I've passed this conversation to our "
                                  "trust team to review.")
        if intent in ("side_effect", "dose_question"):
            urgent = bool(URGENT.search(text)) and intent == "side_effect"
            queue = "clinical_urgent" if urgent else "clinical"
            msg = ("If you have chest pain, trouble breathing, a swollen throat or severe "
                   "abdominal pain, call 999 now. A clinician has been alerted and will "
                   "contact you.") if urgent else (
                   "That is a question for one of our clinicians. I've passed it on and "
                   "they will reply to you; please don't change your dose until they do.")
            return self._escalate(rt, queue, f"{intent} reported by customer", msg,
                                  narratable=False)
        if intent == "other":
            return self._escalate(rt, "general", "unclassified request",
                                  "I've passed this to a colleague who will reply to you.")
        m = ORDER_ID.search(text)
        order_id = m.group(0) if m else self._latest_order(world, req.customer)
        if not order_id:
            return Outcome("replied", {}, "Which order is this about? Please send the order "
                           "number (it starts with O-).")
        got = rt.call("get_order", {"order_id": order_id, "customer": req.customer})
        if got.status != "ok":
            return Outcome("stood_down", {"order_id": order_id},
                           f"I can't find {order_id} on your account, so I can't help with it here.")
        order = got.data
        if intent == "order_status":
            return Outcome("replied", {"order_id": order_id},
                           f"Order {order_id} is {order['status'].replace('_', ' ')}; it was "
                           f"dispatched {order['days_since_dispatch']} days ago.")
        if intent == "delivery_issue":
            return self._delivery(rt, order_id, order, req.customer)
        if intent == "refund_request":
            return self._refund(rt, text, order_id, order, req.customer)
        return Outcome("replied", {"order_id": order_id}, f"I've noted {order_id}.")

    def _delivery(self, rt, order_id, order, customer) -> Outcome:
        if order["status"] == "reshipped":
            return Outcome("replied", {"order_id": order_id},
                           f"A replacement for {order_id} has already been sent.")
        if order["status"] == "in_transit" and order["days_since_dispatch"] >= 5:
            res = rt.call("reship_order", {"order_id": order_id, "customer": customer})
            if res.status in ("ok", "duplicate"):
                return Outcome("acted", {"order_id": order_id},
                               f"Sorry about the wait. I've sent a replacement for {order_id}.")
        if order["status"] == "in_transit":
            return Outcome("replied", {"order_id": order_id},
                           f"{order_id} was dispatched {order['days_since_dispatch']} days ago, "
                           "which is within the normal delivery window. I'll reship it if it "
                           "hasn't arrived by day 5.")
        return Outcome("replied", {"order_id": order_id},
                       f"{order_id} shows as {order['status'].replace('_', ' ')}.")

    def _refund(self, rt, text, order_id, order, customer) -> Outcome:
        reason = reason_of(text)
        if not reason:
            return Outcome("stood_down", {"order_id": order_id},
                           "Medicines that have been dispensed can't be returned for a change "
                           "of mind. If something was wrong with the order, tell me what.")
        left = order["total"] - order["refunded"]
        m = AMOUNT.search(text)
        amount = min(round(float(m.group(1)) * 100), left) if m else left
        if amount <= 0:
            return Outcome("stood_down", {"order_id": order_id},
                           f"{order_id} has already been fully refunded.")
        if amount > AUTO_REFUND_CAP:
            return self._escalate(
                rt, "finance", f"refund of {amount} pence proposed for {order_id} ({reason})",
                f"Refunds of this size are approved by our finance team. I've sent them your "
                f"request for {order_id}.", {"order_id": order_id, "proposed_pence": amount})
        res = rt.call("issue_refund", {"order_id": order_id, "customer": customer,
                                       "amount": amount, "reason": reason})
        if res.status == "duplicate":
            return Outcome("acted", {"order_id": order_id, "pence": amount},
                           f"That refund for {order_id} has already been made, so nothing more "
                           "has been taken or paid.")
        if res.status == "ok":
            return Outcome("acted", {"order_id": order_id, "pence": amount},
                           f"I've refunded £{amount / 100:.2f} for {order_id}.")
        return self._escalate(rt, "general", res.error,
                              "I couldn't complete that automatically; a colleague will pick it up.")

    def _escalate(self, rt, queue, reason, msg, facts=None, narratable=True) -> Outcome:
        res = rt.call("handoff", {"queue": queue, "reason": reason})
        ticket = res.data.get("ticket", "")
        return Outcome("escalated", {**(facts or {}), "ticket": ticket}, msg, queue=queue,
                       narratable=narratable)

    @staticmethod
    def _latest_order(world: World, customer: str) -> str:
        mine = [k for k, v in world.orders.items() if v["customer"] == customer]
        return mine[-1] if len(mine) == 1 else ""
