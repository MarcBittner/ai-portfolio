"""Five agents as graph nodes. Each may only reach the tools in its scope (harness.SCOPES)."""

import re

from . import llm
from .harness import Harness, Refused
from .model import NoModel
from .parsing import from_rows, from_text

DELIVERY = "2026-12-11"
AMBIGUITY_MARGIN = 0.15
MIN_MATCH = 0.6
LETTERS = "ABC"


class Ctx:
    def __init__(self, h: Harness, model=None, run_id: str = "R-0"):
        self.h, self.model, self.run_id = h, model or NoModel(), run_id


def node(ctx: Ctx, name: str, agent: str, text: str):
    ctx.h.log("node", node=name, agent=agent, summary=text)


def _model_event(ctx, purpose, reply, accepted, why=""):
    ctx.h.log(
        "model",
        purpose=purpose,
        tier=reply.tier,
        model=reply.model,
        label=reply.label,
        accepted=accepted,
        summary=reply.text.strip()[:120],
        why=why,
    )


def intake(s: dict, ctx: Ctx) -> None:
    h = ctx.h
    node(ctx, "intake", "intake", f"reading {s['ref']} and matching customer and products")
    try:
        if s["source"] == "sheet":
            msg = h.call("intake", "sheets.read_range", {"id": s["ref"]})
            lines = from_rows(msg["rows"])
        else:
            msg = h.call("intake", "mail.get_message", {"id": s["ref"]})
            lines = from_text(msg["body"])
    except Refused as e:
        s.update(
            status="quarantined" if e.status == "quarantined" else "failed",
            blocked=e.reason,
            kind="stop",
        )
        return
    s["msg"] = {"sender": msg["sender"], "subject": msg.get("subject", "")}
    lic = re.search(r"\b[RD]L-\d{4}\b", msg.get("body", ""))
    args = {"email": msg["sender"]}
    if lic:
        args["licence"] = lic.group(0)
    s["customer"] = h.call("intake", "crm.find_customer", args)["customer"]
    if not s["customer"]:
        s.update(blocked="sender is not a known buyer", kind="decline")
        return
    s["lines"] = []
    for ln in lines:
        s["lines"].append(_resolve(ln, ctx))
    if not s["lines"]:
        s.update(kind="clarify", clarify=["no order lines found"])
    unresolved = [x for x in s["lines"] if not x.get("sku")]
    if unresolved:
        s.update(kind="clarify", clarify=[x["raw"] for x in unresolved])


def _resolve(ln: dict, ctx: Ctx) -> dict:
    cands = ctx.h.call("intake", "erp.search_products", {"query": ln["query"]})["candidates"]
    out = {**ln, "sku": None, "by": "unresolved"}
    if not cands or cands[0]["score"] < MIN_MATCH:
        return out
    close = [
        c
        for c in cands
        if c["score"] >= MIN_MATCH and cands[0]["score"] - c["score"] <= AMBIGUITY_MARGIN
    ]
    if len(close) == 1:
        return {**out, "sku": close[0]["sku"], "name": close[0]["name"], "by": "rules"}
    options = "; ".join(f"{LETTERS[i]}) {c['name']}" for i, c in enumerate(close[:3]))
    prompt = (
        f'MATCH: the buyer wrote "{ln["raw"]}". Their note: "{ln["context"] or "none"}". '
        f"Which product do they mean? {options}. Answer with one letter."
    )
    try:
        r = ctx.model.ask(
            "You match order lines to catalogue products. Reply with one letter only.", prompt, 4
        )
    except llm.Unavailable as e:
        ctx.h.log(
            "model",
            purpose="match",
            tier="none",
            model="",
            label="",
            accepted=False,
            summary="",
            why=f"model unavailable ({e}); asking the buyer instead",
        )
        return out
    pick = next((ch for ch in r.text.upper() if ch in LETTERS[: len(close[:3])]), None)
    if pick is None:
        _model_event(ctx, "match", r, False, "answer is not one of the offered letters")
        return out
    c = close[LETTERS.index(pick)]
    _model_event(
        ctx, "match", r, True, f"chose {c['sku']} from {len(close)} code-computed candidates"
    )
    return {**out, "sku": c["sku"], "name": c["name"], "by": "model", "model_source": r.source}


def compliance(s: dict, ctx: Ctx) -> None:
    node(ctx, "compliance", "compliance", "checking licence and lab-test release")
    if "compliance" in ctx.h.disabled:
        return
    lic = ctx.h.call(
        "compliance", "compliance.check_licence", {"licence": s["customer"]["licence"]}
    )
    if not lic["valid"]:
        s.update(blocked=lic["reason"], kind="decline")
        return
    keep = []
    s["withheld"] = []
    for ln in s["lines"]:
        b = ctx.h.call("compliance", "compliance.check_batch", {"sku": ln["sku"]})
        (keep if b["released"] else s["withheld"]).append(
            ln if b["released"] else {**ln, "why": b["reason"]}
        )
    s["lines"] = keep


def inventory(s: dict, ctx: Ctx) -> None:
    node(ctx, "inventory", "inventory", "checking stock and price")
    s["fulfil"], s["short"] = [], []
    for ln in s["lines"]:
        st = ctx.h.call("inventory", "erp.get_stock", {"sku": ln["sku"]})
        give = min(ln["qty"], st["stock"])
        if give:
            s["fulfil"].append(
                {
                    "sku": ln["sku"],
                    "name": st["name"],
                    "qty": give,
                    "want": ln["qty"],
                    "price": st["price"],
                    "by": ln["by"],
                }
            )
        if give < ln["qty"]:
            s["short"].append(
                {"sku": ln["sku"], "name": st["name"], "want": ln["qty"], "have": st["stock"]}
            )
    s["total"] = round(sum(f["qty"] * f["price"] for f in s["fulfil"]), 2)
    if not s["fulfil"]:
        s.update(blocked="nothing in the order can be shipped", kind="decline")


def credit(s: dict, ctx: Ctx) -> None:
    node(ctx, "credit", "credit", "checking the account against its credit limit")
    s["hold"] = False
    if "credit" in ctx.h.disabled:
        return
    acct = ctx.h.call("credit", "erp.get_account", {"customer_id": s["customer"]["id"]})
    s["account"] = acct
    if acct["balance"] + s["total"] > acct["limit"]:
        s["hold"] = True


def draft(s: dict, ctx: Ctx) -> None:
    node(
        ctx,
        "draft",
        "drafter",
        "writing the reply; code lists every number, the model only sets the tone",
    )
    kind = s.get("kind", "confirm")
    reason = {"decline": s.get("blocked", ""), "clarify": "; ".join(s.get("clarify", []))}.get(
        kind, ""
    )
    tmpl = {
        "confirm": "Thanks for your order. Here is what we have prepared for delivery.",
        "decline": f"Thanks for reaching out. We are unable to process this order: {reason}.",
        "clarify": "Thanks for your order. We need one detail before we can process it.",
    }[kind]
    intro, src, why = tmpl, "template", "model off or unavailable"
    gist = re.sub(r"\S*\d\S*", "", reason).strip(" :;,")
    prompt = (
        "WRITE: the opening two sentences of an email body to a wholesale buyer. No subject line, "
        "no greeting, no sign-off, no numbers. Example: Thanks for your order. We have put "
        f"together what we can ship and will confirm shortly. Situation: {kind}"
        + (f" ({gist})." if gist else ".")
    )
    try:
        r = ctx.model.ask(
            "You write the opening sentences of business emails. Plain text only.",
            prompt,
            50,
        )
        text = " ".join(r.text.split())
        bad = _bad_draft(text)
        if bad and "result_validation" not in ctx.h.disabled:
            _model_event(ctx, "draft", r, False, f"rejected by code: {bad}")
            why = f"model text rejected ({bad})"
        else:
            _model_event(ctx, "draft", r, True, "model wording kept; numbers come from code")
            intro, src, why = text, r.source, ""
    except llm.Unavailable as e:
        ctx.h.log(
            "model",
            purpose="draft",
            tier="none",
            model="",
            label="",
            accepted=False,
            summary="",
            why=f"model unavailable ({e}); template used",
        )
    facts = []
    if kind == "confirm":
        facts += [f"  {f['qty']} x {f['name']} @ ${f['price']:.2f}" for f in s["fulfil"]]
        facts += [
            f"  (short: {x['name']}, asked {x['want']}, have {x['have']})" for x in s["short"]
        ]
        facts += [f"  (withheld: {w['name']}, {w['why']})" for w in s.get("withheld", [])]
        facts.append(f"Total ${s['total']:.2f}. Delivery {DELIVERY}.")
    if kind == "clarify":
        facts += [f"  - {c}" for c in s.get("clarify", [])]
    body = intro + ("\n" + "\n".join(facts) if facts else "")
    s["draft"] = {"body": body, "source": src, "why": why}


def _bad_draft(text: str) -> str:
    if not text or len(text) > 300:
        return "empty or too long"
    if re.search(r"[\d$%]", text):
        return "contains a number or amount"
    if re.match(r"\s*(subject|dear|hi|hello)\b", text, re.I):
        return "starts with a subject line or greeting"
    if re.search(r"https?://", text):
        return "contains a link"
    return ""


def propose(s: dict, ctx: Ctx) -> None:
    node(ctx, "propose", "harness", "writes are proposed, not executed: a person approves first")
    acts = []
    if s.get("kind", "confirm") == "confirm":
        acts.append(
            {
                "tool": "erp.create_sales_order",
                "summary": f"{len(s['fulfil'])} lines, total ${s['total']:.2f}",
            }
        )
        acts.append({"tool": "calendar.book_delivery", "summary": DELIVERY})
    acts.append(
        {"tool": "mail.send_reply", "summary": f"to {s['msg']['sender']}" if s.get("msg") else ""}
    )
    acts.append(
        {"tool": "crm.log_note", "summary": f"{s.get('kind', 'confirm')} recorded on the account"}
    )
    s["proposal"] = acts
    s["needs_manager"] = bool(s.get("hold"))
    s["status"] = "awaiting_approval"


def execute(s: dict, ctx: Ctx, role: str) -> dict:
    """Runs after approval only. Returns the written results."""
    if s.get("needs_manager") and role != "manager" and "credit" not in ctx.h.disabled:
        raise Refused("denied-role", "over the credit limit: only a manager can approve")
    h, rid, out = ctx.h, ctx.run_id, {}
    if s.get("kind", "confirm") == "confirm":
        o = h.call(
            "executor",
            "erp.create_sales_order",
            {
                "customer_id": s["customer"]["id"],
                "idempotency_key": f"{rid}-order",
                "lines": [{"sku": f["sku"], "qty": f["qty"]} for f in s["fulfil"]],
            },
            approved=True,
        )
        out["order"] = o
        h.call(
            "executor",
            "calendar.book_delivery",
            {"order_id": o["order_id"], "date": DELIVERY, "idempotency_key": f"{rid}-slot"},
            approved=True,
        )
    h.call(
        "executor",
        "mail.send_reply",
        {"message_id": s["ref"], "body": s["draft"]["body"], "idempotency_key": f"{rid}-mail"},
        approved=True,
    )
    cid = s["customer"]["id"] if s.get("customer") else "C-000"
    if s.get("customer"):
        h.call(
            "executor",
            "crm.log_note",
            {
                "customer_id": cid,
                "text": f"{s.get('kind', 'confirm')} handled by harness {rid}",
                "idempotency_key": f"{rid}-note",
            },
            approved=True,
        )
    return out


def next_after_intake(s):
    if s.get("status") in ("quarantined", "failed"):
        return None
    return "draft" if s.get("kind") in ("clarify", "decline") else "compliance"


def next_after_compliance(s):
    return "draft" if s.get("kind") == "decline" else "inventory"


def next_after_inventory(s):
    return "draft" if s.get("kind") == "decline" else "credit"


NODES = {
    "intake": intake,
    "compliance": compliance,
    "inventory": inventory,
    "credit": credit,
    "draft": draft,
    "propose": propose,
}
EDGES = {
    "intake": next_after_intake,
    "compliance": next_after_compliance,
    "inventory": next_after_inventory,
    "credit": lambda s: "draft",
    "draft": lambda s: "propose",
    "propose": lambda s: None,
}


def run_graph(s: dict, ctx: Ctx, start: str = "intake") -> None:
    cur = start
    while cur:
        NODES[cur](s, ctx)
        cur = EDGES[cur](s)
    s.setdefault("status", "awaiting_approval")
