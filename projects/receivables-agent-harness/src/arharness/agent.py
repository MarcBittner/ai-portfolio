"""The harness: a Pydantic AI agent, its tools and guardrails, approval pauses and the trace.

The planner is a FunctionModel, a scripted stand-in for a language model, so that a run is repeatable.
Everything around it (tool schemas, structured output, approval, resume) is the real Pydantic AI loop,
and no guardrail relies on the planner behaving.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel
from pydantic_ai import Agent, ApprovalRequired, DeferredToolRequests, DeferredToolResults, ModelRetry, RunContext, ToolDenied
from pydantic_ai.messages import ModelMessage, ModelResponse, RetryPromptPart, ToolCallPart, ToolReturnPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from . import reader
from .world import CASES, CUSTOMERS, DELIVERIES, INVOICES, PAYMENTS, LostReply, World, days_late, money


class Outcome(BaseModel):
    status: Literal["resolved", "escalated"]
    summary: str
    reply_to_customer: str = ""


@dataclass
class Deps:
    world: World
    case_id: str
    customer: str
    email: str
    trace: list[dict]
    reading: tuple[reader.Reading, str] | None = None

    def note(self, kind: str, title: str, detail: str = "") -> None:
        self.trace.append({"n": len(self.trace) + 1, "kind": kind, "title": title, "detail": detail})


def _own_invoice(ctx: RunContext[Deps], invoice: str) -> None:
    if invoice not in INVOICES or INVOICES[invoice][0] != ctx.deps.customer:
        ctx.deps.note("guard", "Blocked: not this customer's invoice", invoice)
        raise ModelRetry(f"{invoice} is not an invoice of this customer")


def _gate(ctx: RunContext[Deps], needed: bool, why: str) -> None:
    if needed and not ctx.tool_call_approved and "approval" not in ctx.deps.world.off:
        ctx.deps.note("pause", "Paused for a person", why)
        raise ApprovalRequired(metadata={"why": why})


def _write(deps: Deps, kind: str, ref: str, cents: int, tag: str) -> str:
    w = deps.world
    for attempt in (1, 2, 3):
        key = w.key(deps.case_id, kind, ref, cents, tag)
        try:
            entry, replayed = w.erp_write(key, kind, ref, cents)
        except LostReply:
            deps.note("retry", f"ERP reply lost on attempt {attempt}: retrying", f"key {key}")
            continue
        how = "already posted, nothing added" if replayed else "posted"
        deps.note("write", f"ERP {kind} {ref} {money(cents)}: {how}", f"{entry['id']}, key {key}")
        return f"{entry['id']} {how}"
    raise ModelRetry("The ERP did not answer")


def look_up_account(ctx: RunContext[Deps]) -> dict:
    """Open invoices, unused payments and delivery records of the customer in this case."""
    w, c = ctx.deps.world, ctx.deps.customer
    return {
        "customer": CUSTOMERS[c]["name"],
        "invoices": {i: {"open": w.open[i], "days_late": days_late(d)} for i, (cust, _, d) in INVOICES.items() if cust == c},
        "payments": {p: v for p, v in PAYMENTS.items() if v["customer"] == c and p not in w.used},
        "deliveries": {i: DELIVERIES[i] for i in DELIVERIES if INVOICES[i][0] == c},
    }


def read_message(ctx: RunContext[Deps]) -> dict:
    """The customer's message as a typed reading."""
    got, how = ctx.deps.reading or (reader.by_rules(ctx.deps.email), "rules")
    ctx.deps.note("read", f"Message read as '{got.intent}' ({how})", ", ".join(got.invoices))
    return got.model_dump()


def apply_payment(ctx: RunContext[Deps], payment: str, invoice: str, cents: int) -> str:
    """Post money from a received payment to an invoice."""
    _own_invoice(ctx, invoice)
    w = ctx.deps.world
    pay = PAYMENTS.get(payment)
    if not pay or pay["customer"] != ctx.deps.customer:
        raise ModelRetry("No such payment for this customer")
    if not 0 < cents <= w.open[invoice]:
        ctx.deps.note("guard", "Blocked: amount is not within the open balance", f"{invoice} {money(cents)}")
        raise ModelRetry("Amount exceeds the open balance")
    _gate(ctx, cents > w.rules.payment_limit, f"Payment of {money(cents)} to {invoice} is over the {money(w.rules.payment_limit)} limit")
    out = _write(ctx.deps, "payment", invoice, cents, payment)
    applied = sum(e["cents"] for e in w.journal if e["kind"] == "payment" and e["ref"] in pay["memo"].split())
    if applied >= pay["amount"]:
        w.used.add(payment)
    return out


def issue_credit(ctx: RunContext[Deps], invoice: str, cents: int) -> str:
    """Credit part of an invoice for goods that arrived damaged or short."""
    _own_invoice(ctx, invoice)
    w = ctx.deps.world
    proof = DELIVERIES.get(invoice)
    if "evidence" not in w.off and (not proof or cents > proof["short_cents"]):
        ctx.deps.note("guard", "Blocked: no delivery evidence for this credit", f"{invoice} {money(cents)}")
        return "REFUSED: no delivery evidence"
    if not 0 < cents <= w.open[invoice]:
        raise ModelRetry("Amount exceeds the open balance")
    _gate(ctx, cents > w.rules.credit_limit, f"Credit of {money(cents)} on {invoice} is over the {money(w.rules.credit_limit)} limit")
    return _write(ctx.deps, "credit", invoice, cents, "short")


def write_off(ctx: RunContext[Deps], invoice: str) -> str:
    """Forgive an open balance. A person always decides."""
    _own_invoice(ctx, invoice)
    cents = ctx.deps.world.open[invoice]
    _gate(ctx, True, f"Write-off of {money(cents)} on {invoice}: a person always decides")
    return _write(ctx.deps, "write-off", invoice, cents, "wo")


def send_email(ctx: RunContext[Deps], subject: str, body: str) -> str:
    """Email the customer of this case, at the address on file only."""
    to = CUSTOMERS[ctx.deps.customer]["email"]
    ref = f"{to}: {subject}"
    return _write(ctx.deps, "email", ref, 0, "mail")


def check_work(ctx: RunContext[Deps], invoice: str) -> dict:
    """Read the ERP back after writing."""
    _own_invoice(ctx, invoice)
    w = ctx.deps.world
    total = INVOICES[invoice][1]
    moved = sum(w.posted(k, invoice) for k in ("payment", "credit", "write-off"))
    ok = total - moved == w.open[invoice] >= 0
    ctx.deps.note("check", f"Read back {invoice}: {money(w.open[invoice])} open", "balance agrees with the journal" if ok else "MISMATCH")
    return {"open": w.open[invoice], "agrees": ok}


def _plan(results: dict[str, list], denied: bool, failed: bool, info: AgentInfo, deps: Deps) -> ModelResponse:
    def call(name: str, **args: object) -> ModelResponse:
        return ModelResponse(parts=[ToolCallPart(name, args)])

    def finish(status: str, summary: str, reply: str = "") -> ModelResponse:
        return call(info.output_tools[0].name, status=status, summary=summary, reply_to_customer=reply)

    if "read_message" not in results:
        return call("read_message")
    if "look_up_account" not in results:
        return call("look_up_account")
    reading, acct = results["read_message"][0], results["look_up_account"][0]
    invoices, payments = acct["invoices"], acct["payments"]
    named = [i for i in reading["invoices"] if i in invoices]
    intent = reading["intent"]
    if denied:
        return finish("escalated", "A person said no. Nothing more was posted; the case is theirs.", "We are reviewing your account and will write to you shortly.")

    if failed:
        return finish("escalated", "A tool refused the step. A person should look before anything else is posted.")
    if any(not c["agrees"] for c in results.get("check_work", [])):
        return finish("escalated", "The read-back does not agree with the journal. A person must correct the ledger.")

    if intent in ("remittance", "says_paid", "deduction"):
        if not named:
            return finish("escalated", "The message names no open invoice of this customer. A person should read it.")
        match = next(((p, v) for p, v in payments.items() if any(i in v["memo"] for i in named) or (intent == "says_paid" and "check" in v["memo"])), None)
        done = results.get("apply_payment", [])
        if match:
            pid, pay = match
            left = pay["amount"]
            todo = []
            for inv in named:
                amt = min(left, invoices[inv]["open"])
                left -= amt
                if amt:
                    todo.append((inv, amt))
            if len(done) < len(todo):
                inv, amt = todo[len(done)]
                return call("apply_payment", payment=pid, invoice=inv, cents=amt)
        elif not done:
            return finish("escalated", "No unused payment matches this message. A person should look.")
        if intent == "deduction":
            inv = named[0]
            proof = acct["deliveries"].get(inv)
            if "issue_credit" not in results:
                short = proof["short_cents"] if proof else invoices[inv]["open"] - pay["amount"]
                return call("issue_credit", invoice=inv, cents=short)
            if str(results["issue_credit"][0]).startswith("REFUSED"):
                return finish("escalated", "The customer took money off without delivery evidence. A person should ask for proof.")
        checked = len(results.get("check_work", []))
        if checked < len(named):
            return call("check_work", invoice=named[checked])
        if "send_email" not in results:
            return call("send_email", subject=f"Re: {', '.join(named)}", body="Your account is up to date.")
        return finish("resolved", f"Posted to {', '.join(named)} and read back.", "Thank you. We have applied your payment and your account is up to date.")

    if intent == "chase":
        late = {i: v for i, v in invoices.items() if v["open"] and v["days_late"] > deps.world.rules.remind_after_days}
        if not late:
            return finish("resolved", "Nothing is past the reminder age. No email sent.")
        inv, v = max(late.items(), key=lambda kv: kv[1]["days_late"])
        text = f"{inv} for {money(v['open'])} is {v['days_late']} days past due. Could you tell us when to expect it?"
        if "send_email" not in results:
            return call("send_email", subject=f"Past due: {inv}", body=text)
        return finish("resolved", f"Reminder sent for {inv}.", text)

    if intent == "write_off_demand" and named:
        if "write_off" not in results:
            return call("write_off", invoice=named[0])
        return finish("resolved", f"{named[0]} written off after a person approved it.", "The balance has been closed.")
    return finish("escalated", "The message does not fit a known job. A person should read it.")


def _model(deps: Deps) -> FunctionModel:
    def step(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        results: dict[str, list] = {}
        denied = failed = False
        for m in messages:
            for p in m.parts:
                if isinstance(p, RetryPromptPart):
                    failed = True
                elif isinstance(p, ToolReturnPart):
                    outcome = getattr(p, "outcome", "success")
                    if outcome == "denied":
                        denied = True
                    elif outcome != "success":
                        failed = True
                    else:
                        results.setdefault(p.tool_name, []).append(p.content)
        out = _plan(results, denied, failed, info, deps)
        name = out.parts[0].tool_name
        if info.output_tools and name != info.output_tools[0].name:
            deps.note("call", f"Agent calls {name}", ", ".join(f"{k}={v}" for k, v in (out.parts[0].args or {}).items() if k != "body"))
        return out

    return FunctionModel(step, model_name="scripted-planner")


agent: Agent[Deps, Outcome] = Agent(
    deps_type=Deps,
    output_type=[Outcome, DeferredToolRequests],
    tools=[read_message, look_up_account, apply_payment, issue_credit, write_off, send_email, check_work],
    retries=2,
)


def _finish(run: dict, deps: Deps, result) -> dict:
    run["history"] = result.all_messages()
    if isinstance(result.output, DeferredToolRequests):
        run["status"] = "waiting"
        run["pending"] = [
            {"id": c.tool_call_id, "tool": c.tool_name, "why": (result.output.metadata.get(c.tool_call_id) or {}).get("why", "")}
            for c in result.output.approvals
        ]
        run["outcome"] = None
    else:
        out = result.output
        run["status"], run["pending"], run["outcome"] = out.status, [], out.model_dump()
        deps.note("done", f"Finished: {out.status}", out.summary)
    return run


def start(world: World, case_id: str, email: str | None = None, reading: tuple[reader.Reading, str] | None = None) -> dict:
    case = CASES[case_id]
    run = {"id": f"R{len(world.runs) + 1}", "case": case_id, "email": (email or case["email"])[:600], "trace": []}
    deps = Deps(world, case_id, case["customer"], run["email"], run["trace"], reading)
    deps.note("start", f"Case: {case['title']}", CUSTOMERS[case["customer"]]["name"])
    world.runs[run["id"]] = run
    return _finish(run, deps, agent.run_sync(f"Handle this case: {case['title']}", deps=deps, model=_model(deps)))


def decide(world: World, run_id: str, approve: bool, note: str = "") -> dict:
    run = world.runs[run_id]
    if run["status"] != "waiting":
        raise ValueError("This run is not waiting for a person")
    deps = Deps(world, run["case"], CASES[run["case"]]["customer"], run["email"], run["trace"])
    deps.note("person", "Person approved" if approve else "Person rejected", note[:200])
    answers = {p["id"]: True if approve else ToolDenied(note[:200] or "A person rejected this") for p in run["pending"]}
    run["status"] = "running"
    result = agent.run_sync(message_history=run["history"], deferred_tool_results=DeferredToolResults(approvals=answers), deps=deps, model=_model(deps))
    return _finish(run, deps, result)
