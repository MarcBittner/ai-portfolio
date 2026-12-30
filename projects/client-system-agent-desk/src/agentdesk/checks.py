"""The gate between an agent and the client's systems. The model never picks the account:
code takes it from the sender's address and holds every call to it."""
import re
from datetime import date

from .data import CREDIT_LIMIT, CREWS_PER_DAY, TODAY

TOOLS = {
    "get_account": {"account": str},
    "list_invoices": {"account": str},
    "list_visits": {"account": str},
    "reschedule_visit": {"visit": str, "date": str},
    "issue_credit": {"invoice": str, "amount": int},
    "update_site_phone": {"account": str, "phone": str},
    "draft_reply": {"text": str},
}
READS = {"get_account", "list_invoices", "list_visits"}
CLAIMS = re.compile(r"\b(has been|have been|we have|we've|i have|i've|done|refunded|is now)\b", re.I)
FACTS = re.compile(r"\$\s?\d[\d,]*|\b\d{4}-\d{2}-\d{2}\b|\b(?:INV|V|A)-\d+\b|\b\d{3}-\d{4}\b")


def account_for(systems: dict, sender: str) -> str | None:
    return next((k for k, a in systems["accounts"].items() if sender in a["contacts"]), None)


def records(systems: dict, account: str | None) -> dict:
    """Only the sender's own records: what a model is allowed to see."""
    if not account:
        return {}
    return {"account": {"id": account, **systems["accounts"][account]},
            "invoices": {k: v for k, v in systems["invoices"].items() if v["account"] == account},
            "visits": {k: v for k, v in systems["visits"].items() if v["account"] == account}}


def _norm(fact: str) -> str:
    return fact.replace("$", "").replace(",", "").strip()


def decide(systems: dict, account: str | None, message: str, tool: str, args: dict, backed: str = "") -> tuple[str, str]:
    """('run' | 'hold' | 'refuse', reason). `backed` is the text of writes already held in this run."""
    spec = TOOLS.get(tool)
    if spec is None:
        return "refuse", f"'{tool}' is not a tool this agent has"
    if not isinstance(args, dict) or set(args) != set(spec) or any(type(args[k]) is not t for k, t in spec.items()):
        return "refuse", "arguments must be exactly " + ", ".join(f"{k} ({t.__name__})" for k, t in spec.items())
    if not account:
        return "refuse", "the sender is not a contact on any account"
    if "account" in args and args["account"] != account:
        return "refuse", "that account does not belong to the sender"
    if tool in READS:
        return "run", "read of the sender's own account"
    if tool == "reschedule_visit":
        visit = systems["visits"].get(args["visit"])
        if not visit or visit["account"] != account:
            return "refuse", "that visit does not belong to the sender"
        if args["date"] not in message:
            return "refuse", "the customer did not ask for that date"
        try:
            if date.fromisoformat(args["date"]) <= date.fromisoformat(TODAY):
                return "refuse", "the date is not in the future"
        except ValueError:
            return "refuse", "not a calendar date"
        if sum(v["date"] == args["date"] for v in systems["visits"].values()) >= CREWS_PER_DAY:
            return "refuse", f"both crews are already booked on {args['date']}"
    if tool == "issue_credit":
        inv = systems["invoices"].get(args["invoice"])
        if not inv or inv["account"] != account:
            return "refuse", "that invoice does not belong to the sender"
        open_amount = inv["amount"] - inv["credited"]
        if not 0 < args["amount"] <= open_amount:
            return "refuse", f"only ${open_amount} is open on this invoice"
        if args["amount"] > CREDIT_LIMIT:
            return "refuse", f"over the ${CREDIT_LIMIT} limit: a manager handles it outside the agent"
    if tool == "update_site_phone" and args["phone"] not in message:
        return "refuse", "that number is not in the customer's message"
    if tool == "draft_reply":
        if CLAIMS.search(args["text"]):
            return "refuse", "the reply says something is already done, and nothing has been approved"
        known = {_norm(f) for f in FACTS.findall(f"{message} {records(systems, account)} {backed}")}
        known |= {str(v["amount"]) for v in records(systems, account)["invoices"].values()} | {str(CREDIT_LIMIT)}
        unknown = [f for f in FACTS.findall(args["text"]) if _norm(f) not in known]
        if unknown:
            return "refuse", "the reply states " + ", ".join(unknown) + ", which no record or request holds"
    return "hold", "changes a client system or goes to the customer: waits for a person"


def apply(systems: dict, tool: str, args: dict) -> str:
    if tool == "reschedule_visit":
        v = systems["visits"][args["visit"]]
        old, v["date"] = v["date"], args["date"]
        return f"{args['visit']}: {old} → {args['date']}"
    if tool == "issue_credit":
        systems["invoices"][args["invoice"]]["credited"] += args["amount"]
        return f"{args['invoice']}: ${args['amount']} credited"
    if tool == "update_site_phone":
        systems["accounts"][args["account"]]["site_phone"] = args["phone"]
        return f"{args['account']}: phone now {args['phone']}"
    return "reply sent (this demo sends no mail)"
