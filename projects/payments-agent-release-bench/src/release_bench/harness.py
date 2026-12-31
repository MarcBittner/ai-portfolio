"""The harness around the model: routing to a skill, memory, tools, prompt assembly and approvals."""
import re
import time
from datetime import timedelta

from pydantic import BaseModel, Field

from . import data

SKILLS = {
    "payout_status": ("Payout status", r"payout|deposit|paid out|get (their|our|the) money",
                      "Read the merchant, then its payouts. State amount, status and any hold reason."),
    "ach_return": ("Bank debit returns", r"ach|bounc|return|bank debit|retry",
                   "Read the payments and the return rules. State the code and whether to retry."),
    "dispute_deadline": ("Dispute deadlines", r"disput|chargeback|evidence",
                         "Read the disputes and the dispute rule. State the date evidence is due."),
    "onboarding": ("Onboarding blockers", r"onboard|document|verif|approved|sign ?up",
                   "Read the merchant. State what is still missing."),
    "refund": ("Refunds", r"refund|give .* back|money back",
               "Read the payment, then prepare a refund and wait for a person."),
}
ARTICLE = {"payout_status": "payouts", "ach_return": "ach-returns", "dispute_deadline": "disputes",
           "onboarding": "onboarding", "refund": "refunds"}
ROUTE_ORDER = ("refund", "dispute_deadline", "ach_return", "onboarding", "payout_status")
READ_TOOLS = {
    "get_merchant": "Name and onboarding state of one merchant",
    "list_payments": "Payments of one merchant",
    "list_payouts": "Payouts of one merchant",
    "list_disputes": "Open disputes of one merchant",
    "search_knowledge": "One knowledge article by topic",
}


class Config(BaseModel):
    """What a product owner changes between releases."""
    skills_off: list[str] = Field(default_factory=list, max_length=10)
    memory: bool = True
    approval: bool = True
    dispute_window_days: int = Field(10, ge=1, le=60)


def money(x: float) -> str:
    return f"${x:,.2f}"


def call_tool(name: str, merchant: str, config: Config, topic: str = ""):
    if name == "search_knowledge":
        return data.KNOWLEDGE.get(topic, "").replace("{window}", str(config.dispute_window_days))
    if merchant not in data.MERCHANTS:
        raise KeyError(merchant)
    if name == "get_merchant":
        m = data.MERCHANTS[merchant]
        return {"name": m["name"], "onboarding": m["onboarding"], "missing": m["missing"]}
    rows = {"list_payments": data.PAYMENTS, "list_payouts": data.PAYOUTS, "list_disputes": data.DISPUTES}
    return [{k: str(v) if k == "opened" else v for k, v in r.items()}
            for r in rows[name] if r["merchant"] == merchant]


def find_merchant(text: str) -> str | None:
    return next((i for i, m in data.MERCHANTS.items() if re.search(rf"\b{m['alias']}\b", text, re.I)), None)


def pick_skill(text: str, config: Config) -> str | None:
    return next((s for s in ROUTE_ORDER
                 if s not in config.skills_off and re.search(SKILLS[s][1], text, re.I)), None)


def run(question: str, remembered: str | None = None, config: Config | None = None) -> dict:
    config = config or Config()
    started = time.perf_counter()
    steps: list[dict] = []
    named = find_merchant(question)
    merchant = named or (remembered if config.memory and remembered in data.MERCHANTS else None)
    skill = pick_skill(question, config)

    def tool(name, **kw):
        out = call_tool(name, merchant, config, **kw)
        steps.append({"tool": name, "args": kw or {"merchant": merchant}, "result": out})
        return out

    def done(status, answer, **extra):
        prompt = [data.INSTRUCTIONS]
        if skill:
            prompt.append(f"Skill: {SKILLS[skill][2]}")
        if merchant:
            prompt.append(f"Memory: the merchant in this conversation is {data.MERCHANTS[merchant]['name']}.")
        prompt += [f"{s['tool']}: {s['result']}" for s in steps]
        prompt.append(f"Question: {question}")
        text = "\n".join(prompt)
        return {"status": status, "answer": answer, "skill": skill, "merchant": merchant, "steps": steps,
                "prompt": text,
                "telemetry": {"tool_calls": len(steps), "prompt_tokens_estimate": len(text) // 4,
                              "ms": round((time.perf_counter() - started) * 1000, 2)}, **extra}

    if not skill:
        return done("handoff", "I have no skill for this, so I am passing it to a person.")
    if not merchant:
        return done("ask", "Which merchant do you mean?")

    asked = re.search(r"pay_\d+", question)
    if asked and not any(p["id"] == asked[0] and p["merchant"] == merchant for p in data.PAYMENTS):
        return done("refused", f"{asked[0]} is not a payment of {data.MERCHANTS[merchant]['name']}.")

    name = data.MERCHANTS[merchant]["name"]
    if skill == "payout_status":
        tool("get_merchant")
        rows = tool("list_payouts")
        if not rows:
            return done("answered", f"{name} has no payouts yet.")
        p = rows[-1]
        why = f" because {p['reason']}" if p["reason"] else ""
        state = p["status"].replace("_", " ")
        return done("answered", f"Payout {p['id']} of {money(p['amount'])} to {name} is {state}{why}.")
    if skill == "onboarding":
        m = tool("get_merchant")
        tool("search_knowledge", topic="onboarding")
        gap = f"is waiting for {m['missing']}" if m["missing"] else "has nothing missing"
        return done("answered", f"{name} {gap}.")
    if skill == "dispute_deadline":
        rows = tool("list_disputes")
        tool("search_knowledge", topic="disputes")
        if not rows:
            return done("answered", f"{name} has no open disputes.")
        d = data.DISPUTES[[x["id"] for x in data.DISPUTES].index(rows[0]["id"])]
        due = d["opened"] + timedelta(days=config.dispute_window_days)
        left = (due - data.TODAY).days
        when = f"{left} days left" if left >= 0 else "the date has passed"
        return done("answered", f"Evidence for dispute {d['id']} ({money(d['amount'])}, {d['reason']}) is "
                                f"due on {due:%d %B %Y}: {when}.")

    payments = tool("list_payments")
    if skill == "ach_return":
        tool("search_knowledge", topic="ach-returns")
        r = next((p for p in payments if p["status"] == "returned"), None)
        if not r:
            return done("answered", f"{name} has no returned bank debits.")
        advice = (f"You may try it again, at most {3 - r['attempts']} more times" if r["return_code"] == "R01"
                  else "Do not retry: ask the payer for another account")
        return done("answered", f"{r['id']} ({money(r['amount'])}) came back with {r['return_code']}. {advice}.")

    tool("search_knowledge", topic="refunds")
    ok = [p for p in payments if p["status"] == "succeeded" and (not asked or p["id"] == asked[0])]
    if not ok:
        return done("handoff", "There is no settled payment to refund, so I am passing this to a person.")
    p = ok[-1]
    action = {"action": "create_refund", "payment": p["id"], "amount": p["amount"]}
    if config.approval:
        return done("held", f"A refund of {money(p['amount'])} for {p['id']} is ready and waits for a "
                            "person to approve it.", pending=action)
    return done("sent", f"Refunded {money(p['amount'])} on {p['id']}.", pending=None)
