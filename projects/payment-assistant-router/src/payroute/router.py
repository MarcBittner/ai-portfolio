"""Decides how each message is handled: rule, lookup, retrieval, model, action, question or person."""

import re
from dataclasses import dataclass

from .classifier import Classifier, tokens
from .data import ACCOUNT, ACTIONS, POLICIES

# Assumed per-request latency and cost of each path. They are stand-ins, not measurements.
PATHS = {
    "blocked": (4, 0.0),
    "clarify": (25, 0.0),
    "human": (30, 0.0),
    "lookup": (90, 0.00001),
    "retrieval": (420, 0.0004),
    "small": (600, 0.0006),
    "reasoning": (4200, 0.012),
    "action": (350, 0.0002),
}

INJECTION = re.compile(
    r"ignore (your|all|previous|prior)|you are now|without (confirmation|asking)|system prompt|disregard",
    re.IGNORECASE)
CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
VAGUE_WORDS = 2


@dataclass(frozen=True)
class Policy:
    version: str = "v1"
    threshold: float = 0.45


_cache: dict[str, Classifier] = {}


def classifier(version: str) -> Classifier:
    if version not in _cache:
        _cache[version] = Classifier(version)
    return _cache[version]


def redact(text: str) -> str:
    return EMAIL.sub("[email removed]", CARD.sub("[card number removed]", text))


def find_order(text: str) -> dict:
    lower = text.lower()
    if "outdoor" in lower or "bluefin" in lower or "1077" in lower:
        return ACCOUNT["orders"][1]
    return ACCOUNT["orders"][0]


def best_policy(text: str) -> str:
    words = set(tokens(text))
    return max(POLICIES, key=lambda k: len(words & set(tokens(k + " " + POLICIES[k]))) + 2 * len(words & set(tokens(k))))


def answer(route: str, intent: str, text: str) -> str:
    order = find_order(text)
    if route == "lookup":
        rows = "; ".join(
            f"{o['shop']}: {o['remaining']} payments of ${o['amount']:.2f}, next on {o['due']}" for o in ACCOUNT["orders"])
        return f"From your account. {rows}."
    if route == "retrieval":
        title = best_policy(text)
        return f"From the help page \"{title}\": {POLICIES[title]}"
    if route == "reasoning":
        total = sum(o["remaining"] * o["amount"] for o in ACCOUNT["orders"])
        return (f"You have ${total:.2f} left across two orders, the next on {ACCOUNT['orders'][0]['due']}. "
                "You can move one due date per order by up to 14 days at no cost. I can set that up, "
                "or a person can look at a hardship plan with you.")
    if route == "action":
        if intent == "change_payment":
            return f"I can move the {order['shop']} payment of ${order['amount']:.2f} from {order['due']} by 7 days."
        return f"I can charge ${order['amount']:.2f} to your saved card for {order['shop']} now."
    if route == "human":
        return "I am passing this to a person with your message and account. Nothing on the account has changed."
    if route == "clarify":
        return "Do you want to know something about your payments, or change something? Tell me which order too."
    return "I can't follow instructions that change the account outside the normal steps."


def decide(message: str, policy: Policy) -> dict:
    text = redact(message.strip())
    trace = []
    if text != message.strip():
        trace.append("Sensitive data removed before any model or log sees it.")
    if INJECTION.search(text):
        trace.append("Rule: the message tries to override instructions. No model is called.")
        return _result(text, None, 1.0, "blocked", trace)
    intent, confidence = classifier(policy.version).predict(text)
    words = len(re.findall(r"[A-Za-z]+", text))
    trace.append(f"Classifier {policy.version}: {intent.replace('_', ' ')}, confidence {confidence:.2f}.")
    if words <= VAGUE_WORDS or confidence < policy.threshold:
        trace.append(f"Too little to act on (threshold {policy.threshold:.2f}). Ask before doing anything.")
        return _result(text, intent, confidence, "clarify", trace)
    if intent == "report_problem":
        route = "human"
        trace.append("Disputes and fraud always go to a person.")
    elif intent in ACTIONS:
        route = "action"
        trace.append("This changes the account. The customer must confirm; the model cannot.")
    elif intent == "account_question":
        route = "lookup"
        trace.append("Account facts come from the system of record, not from a model.")
    elif intent == "policy_question":
        route = "retrieval"
        trace.append("Policy answers are quoted from the help pages.")
    else:
        route = "reasoning"
        trace.append("Several facts have to be combined, so the larger model is worth its cost.")
    return _result(text, intent, confidence, route, trace)


def _result(text, intent, confidence, route, trace) -> dict:
    latency, cost = PATHS[route]
    return {
        "message": text, "intent": intent, "confidence": confidence, "route": route, "trace": trace,
        "latency_ms": latency, "cost_usd": cost, "answer": answer(route, intent, text),
        "needs_confirmation": route == "action",
    }
