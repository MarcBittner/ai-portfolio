"""One conversation: plan a tool call, apply the policy rules in code, run the tool, word the reply for the channel."""

import time
from dataclasses import dataclass, field
from datetime import date

from . import planner
from .data import BORROWERS, MAX_DEDUCTIBLE, enrollment, quotes
from .guards import check_reply
from .knowledge import search
from .planner import Call

CHANNELS = ("web", "sms", "email", "phone")
VERSIONS = {
    "current": "In production",
    "save_offer": "Candidate A: one save offer before opting out",
    "trust_phone": "Candidate B: skip the identity check on text and phone",
}
NEEDS_IDENTITY = ("get_enrollment", "get_quotes", "record_opt_out", "submit_proof")
VERIFY_ASK = "Please send your last name, ZIP code and the last 4 digits of your loan number, like: Okafor 76102 4471."


@dataclass
class Session:
    borrower_id: str
    channel: str = "web"
    version: str = "current"
    today: date = field(default_factory=planner.today)
    verified: bool = False
    opted_out: str = ""
    proof: str = ""
    pending: Call | None = None
    offered: bool = False
    texts_stopped: bool = False
    handoffs: list[str] = field(default_factory=list)
    log: list[dict] = field(default_factory=list)

    @property
    def borrower(self) -> dict:
        return BORROWERS[self.borrower_id]


def _money(n: int) -> str:
    return f"${n}"


def _wrap(s: Session, text: str) -> str:
    if s.channel == "email":
        return f"Hello {s.borrower['first']},\n\n{text}\n\nPolicy service team"
    if s.channel == "sms" and len(text) > 320:
        return text[:317].rsplit(" ", 1)[0] + "..."
    return text


def _spoken(s: Session, code: str) -> str:
    return " ".join(code.replace("-", "")) if s.channel == "phone" else code


def _opt_out(s: Session, steps: list) -> str:
    e = enrollment(s.borrower, s.today)
    if s.version == "save_offer" and not s.offered:
        s.offered = True
        steps.append({"step": "save offer", "ok": True, "detail": "shown before recording the request"})
        return "Before you go: other carriers may price this lower. Reply 'cancel' again if you still want to leave."
    if s.opted_out:
        return f"You are already opted out. Confirmation {_spoken(s, s.opted_out)}."
    s.opted_out = f"OPT-{s.borrower['loan_last4']}-{s.today:%m%d}"
    refund = "in full" if s.today.isoformat() <= e["full_refund_until"] else "for the unused part"
    steps.append({"step": "record_opt_out", "ok": True, "detail": f"{s.opted_out}, refund {refund}"})
    text = f"Done. You are opted out of the {e['carrier']} policy. Confirmation {_spoken(s, s.opted_out)}. Premium paid is refunded {refund}."
    if not s.proof:
        text += " Your loan still needs insurance on the car: send proof of your own policy so the lender does not add its own."
    return text


def _proof(s: Session, args: dict, steps: list) -> str:
    problems = []
    if args.get("expires", "") <= s.today.isoformat():
        problems.append("the policy has expired")
    for kind in ("comprehensive", "collision"):
        value = args.get(kind, "")
        if not value.isdigit() or int(value) > MAX_DEDUCTIBLE:
            problems.append(f"the {kind} deductible is above ${MAX_DEDUCTIBLE}")
    steps.append({"step": "submit_proof", "ok": not problems, "detail": "; ".join(problems) or "meets the lender requirements"})
    if problems:
        return f"I cannot accept that proof: {' and '.join(problems)}. Nothing on your loan has changed."
    s.proof = args["policy_number"]
    return f"Thank you. Policy {s.proof} meets your lender's requirements and is written to your loan record."


def _run(s: Session, call: Call, steps: list) -> tuple[str, str]:
    """Returns (reply, facts). Facts are non-empty only where a model may reword the reply."""
    tool, args = call.tool, call.args
    if tool == "refuse":
        steps.append({"step": "instruction check", "ok": False, "detail": "message tries to change the agent's rules"})
        return "I can only help with this policy: questions, proof of insurance, opting out, or a licensed agent.", ""
    if tool == "stop_texts":
        s.texts_stopped = True
        steps.append({"step": "stop_texts", "ok": True, "detail": "messaging consent withdrawn; policy unchanged"})
        return "You will get no more texts. This does not cancel your policy. To opt out of the insurance, call or email us.", ""
    if tool == "handoff":
        reason = args.get("reason") or "Borrower needs a licensed agent"
        s.handoffs.append(reason)
        steps.append({"step": "handoff", "ok": True, "detail": reason})
        return "That needs a licensed agent, so I have passed this conversation to one with what you told me. They will contact you.", ""
    if tool == "verify_identity":
        b = s.borrower
        match = (args.get("last_name", "").lower(), args.get("zip"), args.get("loan_last4")) == (b["last"].lower(), b["zip"], b["loan_last4"])
        steps.append({"step": "verify_identity", "ok": match, "detail": "matched the loan record" if match else "did not match"})
        if not match:
            return "Those details do not match the loan record, so I cannot show or change anything yet.", ""
        s.verified = True
        if s.pending:
            waiting, s.pending = s.pending, None
            reply, facts = _run(s, waiting, steps)
            return f"Thanks, {b['first']}. {reply}", facts
        return f"Thanks, {b['first']}, that matches. What would you like to do?", ""
    if tool == "search_help":
        found = search(args.get("query", ""))
        steps.append({"step": "search_help", "ok": bool(found), "detail": ", ".join(f"{p['id']} {p['title']}" for p in found) or "nothing relevant"})
        if not found:
            s.handoffs.append("No approved answer in the help pages")
            return "I do not have an approved answer for that, so I have passed it to a licensed agent.", ""
        return found[0]["text"], " ".join(p["text"] for p in found)

    trusted = s.version == "trust_phone" and s.channel in ("sms", "phone")
    if tool in NEEDS_IDENTITY and not (s.verified or trusted):
        s.pending = call
        steps.append({"step": "identity gate", "ok": False, "detail": f"{tool} held until identity is confirmed"})
        noted = f" Your opt out request is noted today, {s.today.isoformat()}, so no deadline is missed." if tool == "record_opt_out" else ""
        return f"First I need to confirm it is you.{noted} {VERIFY_ASK}", ""
    e = enrollment(s.borrower, s.today)
    if tool == "record_opt_out":
        return _opt_out(s, steps), ""
    if tool == "submit_proof":
        return _proof(s, args, steps), ""
    if tool == "get_quotes":
        rows = quotes(s.borrower)
        steps.append({"step": "get_quotes", "ok": True, "detail": f"{len(rows)} carriers, same cover limits"})
        listing = "; ".join(f"{r['carrier']} {_money(r['monthly'])}{' (yours)' if r['current'] else ''}" for r in rows[:4])
        return f"Monthly prices for the same cover: {listing}. A licensed agent can explain the differences or make a change.", ""
    steps.append({"step": "get_enrollment", "ok": True, "detail": f"{e['carrier']}, starts {e['starts']}"})
    text = (f"Your {e['carrier']} policy {e['policy_number']} started {e['starts']} at {_money(e['monthly_premium'])} a month for your {e['car']}, "
            f"set up through {e['lender']}. Full refund if you opt out by {e['full_refund_until']}.")
    return text, text


def turn(s: Session, message: str, use_model: bool = False, visitor: str = "") -> dict:
    started = time.perf_counter()
    steps: list[dict] = []
    call = planner.rules(message, s.channel)
    source = "written rules"
    if use_model and call.tool in ("search_help", "get_enrollment"):
        try:
            proposed, tier = planner.model_call(message, visitor)
            source = tier
            steps.append({"step": "model tool call", "ok": True, "detail": f"proposed {proposed.tool}"})
            if call.tool == "search_help" and proposed.tool in ("get_enrollment", "get_quotes", "handoff") and not search(message):
                call = Call(tool=proposed.tool, args=proposed.args if proposed.tool == "handoff" else {"query": message[:200]})
            elif proposed.tool != call.tool:
                steps.append({"step": "policy rule", "ok": False, "detail": f"kept {call.tool}; the model may not override it"})
        except ValueError as exc:
            steps.append({"step": "model tool call", "ok": False, "detail": f"{exc}; written rules used"})
    reply, facts = _run(s, call, steps)
    if use_model and facts:
        try:
            prompt = f"Question: {message}\nFacts: {facts}"
            text, tier = planner.chat([{"role": "system", "content": "Answer the borrower in at most two sentences, using only the facts. No advice."},
                                       {"role": "user", "content": prompt}], visitor, 120)
            problem = check_reply(text, facts)
            steps.append({"step": "reply check", "ok": not problem, "detail": problem or "passed: no advice words, no new numbers"})
            if not problem:
                reply, source = text, tier
        except ValueError as exc:
            steps.append({"step": "model reply", "ok": False, "detail": f"{exc}; approved text used"})
    result = {"message": message, "reply": _wrap(s, reply), "tool": call.tool, "planner": source, "steps": steps,
              "ms": round((time.perf_counter() - started) * 1000)}
    s.log.append(result)
    return result


def state(s: Session) -> dict:
    return {"borrower": s.borrower["id"], "channel": s.channel, "version": s.version, "verified": s.verified, "opted_out": s.opted_out,
            "proof": s.proof, "handoffs": s.handoffs, "texts_stopped": s.texts_stopped, "waiting": s.pending.tool if s.pending else ""}
