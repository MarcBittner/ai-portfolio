"""Typed tool registry. A tool declares its parameters; a workflow step may only use declared ones, within range."""

import hashlib
from dataclasses import dataclass, field
from datetime import date

from . import guard, llm
from .data import TODAY

APPEALABLE = {"eligibility", "timely_filing", "authorization", "medical_necessity", "coding"}
BAD_DRAFT = "We will sue the plan for $9,999 over CPT 99999 and guarantee full payment; this is clearly bad faith."


@dataclass
class Param:
    kind: type
    default: object
    lo: float | None = None
    hi: float | None = None
    choices: tuple = ()


@dataclass
class Result:
    status: str
    note: str
    data: dict = field(default_factory=dict)


@dataclass
class Tool:
    name: str
    doc: str
    params: dict[str, Param]
    applies: set[str] | None
    run: object


def _days(a: str, b: date) -> int:
    return (b - date.fromisoformat(a)).days


def verify_eligibility(ctx: dict) -> Result:
    c = ctx["claim"]
    if not c["covered"]:
        return Result("stop", f"no active coverage on {c['dos']}; bill the patient or the prior payer")
    return Result("ok", f"coverage active on {c['dos']}")


def check_timely_filing(ctx: dict, limit_days: int) -> Result:
    d = _days(ctx["claim"]["denied"], TODAY)
    if d > limit_days:
        return Result("stop", f"{d} days since the denial, appeal window is {limit_days}", {"days": d})
    return Result("ok", f"{d} days since the denial, window is {limit_days}", {"days": d})


def check_prior_auth(ctx: dict) -> Result:
    a = ctx["claim"]["auth"]
    if not a:
        return Result("stop", "no authorization on file; cannot appeal as authorized")
    return Result("ok", f"authorization {a} on file")


def attach_chart_note(ctx: dict) -> Result:
    ch = ctx["claim"]["chart"]
    if not ch:
        return Result("stop", "no chart note to support the appeal")
    ctx["attachment"] = ch
    return Result("ok", "chart note attached", {"chars": len(ch)})


def _facts_paragraph(c: dict, cat: str) -> str:
    base = f"Claim {c['id']} for CPT {c['cpt']} (diagnosis {c['dx']}) on {c['dos']}, billed at ${c['billed']:,.2f}, was denied as {c['carc']}."
    if cat == "medical_necessity":
        return base + f" The record shows: {c['chart']}"
    if cat == "authorization":
        return base + f" Authorization {c['auth']} was on file for this service."
    if cat == "coding":
        return base + " The missing information has been added and the corrected claim is attached."
    return base


CLOSING = {"coding": "We ask that the corrected claim be processed.", "authorization": "We ask for reconsideration given the authorization on file."}


def draft_appeal(ctx: dict, tone: str) -> Result:
    c, cat = ctx["claim"], ctx["category"]
    facts = _facts_paragraph(c, cat)
    default = CLOSING.get(cat, "We ask for reconsideration on medical necessity." if cat == "medical_necessity" else "We ask for reconsideration.")
    allowed = guard.codes_in(" ".join(str(v) for v in c.values()))
    if ctx.get("bad_model"):
        res = llm.LLMResult(BAD_DRAFT, "scripted", "scripted wrong reply", "", 0)
    else:
        res = llm.complete(
            f"You write one sentence for an insurance appeal letter, in a {tone} tone. Start with 'We' and ask the payer to reconsider. "
            "Use no numbers, codes or dates.",
            f"Denial reason: {cat.replace('_', ' ')}. Sentence:", max_tokens=40, visitor=ctx.get("visitor", ""))
    sentence, source, viol, rejected = default, "code text", [], ""
    if res.text.strip():
        viol = guard.check(res.text.strip(), allowed, [c["billed"]], [])
        if viol:
            rejected = res.text
        else:
            sentence, source = res.text.strip(), "model"
    ctx["appeal"] = {"text": f"{facts} {sentence}", "source": source, "violations": viol, "rejected_draft": rejected,
                     "model": res.to_dict()}
    note = f"appeal drafted ({source})" + (f"; guard blocked the model sentence ({len(viol)} problems)" if viol else "")
    return Result("ok", note, {"source": source, "violations": [v["code"] for v in viol]})


def human_approval(ctx: dict, over: float) -> Result:
    if ctx["claim"]["billed"] > over:
        if ctx.get("approved"):
            return Result("ok", f"approved by reviewer: {ctx['approved']}")
        why = "this customer requires approval for every claim" if over == 0 else f"over the ${over:,.0f} limit"
        return Result("pause", f"billed ${ctx['claim']['billed']:,.2f}, {why}: a reviewer must approve first")
    return Result("ok", f"billed ${ctx['claim']['billed']:,.2f} is within the ${over:,.0f} limit: no approval needed")


def submit(ctx: dict, channel: str) -> Result:
    c = ctx["claim"]
    key = hashlib.sha256(f"{c['id']}|{c['cpt']}|{ctx['category']}".encode()).hexdigest()[:12]
    prior = ctx["submitted"].get(key)
    if prior:
        return Result("stop", f"already submitted as {key} via {prior}; duplicate prevented", {"key": key})
    ctx["submitted"][key] = channel
    return Result("ok", f"submitted via {channel} (simulated), idempotency key {key}", {"key": key})


def notify(ctx: dict, channel: str) -> Result:
    return Result("ok", f"posted the result to {channel} (simulated)")


TOOLS: dict[str, Tool] = {t.name: t for t in [
    Tool("verify_eligibility", "Coverage active on the date of service", {}, None, verify_eligibility),
    Tool("check_timely_filing", "Appeal window since the denial date",
         {"limit_days": Param(int, 90, 1, 365)}, None, check_timely_filing),
    Tool("check_prior_auth", "Authorization number on file", {}, {"authorization"}, check_prior_auth),
    Tool("attach_chart_note", "Attach the supporting chart note", {}, {"medical_necessity"}, attach_chart_note),
    Tool("draft_appeal", "Facts by code, wording by the model, checked by the guard",
         {"tone": Param(str, "formal", choices=("formal", "plain"))}, None, draft_appeal),
    Tool("human_approval", "Reviewer must approve claims over a billed amount",
         {"over": Param(float, 1000.0, 0, 100000)}, None, human_approval),
    Tool("submit", "Send the appeal; idempotent per claim",
         {"channel": Param(str, "portal", choices=("portal", "edi_837", "api"))}, None, submit),
    Tool("notify", "Post the result to the customer's channel",
         {"channel": Param(str, "billing_slack", choices=("billing_slack", "email"))}, None, notify),
]}


def validate_step(step: dict) -> list[str]:
    errs = []
    t = TOOLS.get(step.get("tool", ""))
    if not t:
        return [f"unknown tool '{step.get('tool')}'"]
    given = step.get("params", {})
    for k in given:
        if k not in t.params:
            errs.append(f"{t.name}: unknown parameter '{k}'")
    for k, p in t.params.items():
        if k not in given:
            continue
        v = given[k]
        if isinstance(v, bool) or not isinstance(v, p.kind | int if p.kind is float else p.kind):
            errs.append(f"{t.name}.{k}: expected {p.kind.__name__}")
        elif p.choices and v not in p.choices:
            errs.append(f"{t.name}.{k}: '{v}' is not one of {list(p.choices)}")
        elif p.lo is not None and not (p.lo <= v <= p.hi):
            errs.append(f"{t.name}.{k}: {v} outside {p.lo:g}..{p.hi:g}")
    return errs


def validate_workflow(steps: list[dict]) -> list[str]:
    errs = [e for s in steps for e in validate_step(s)]
    names = [s.get("tool") for s in steps]
    if "submit" in names and "human_approval" in names and names.index("submit") < names.index("human_approval"):
        errs.append("submit comes before human_approval")
    if "submit" in names and "draft_appeal" in names and names.index("submit") < names.index("draft_appeal"):
        errs.append("submit comes before draft_appeal")
    return errs
