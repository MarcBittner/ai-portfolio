"""Who picks the next step. The model is one chooser among several, and code checks it."""

import re
from dataclasses import dataclass

from . import llm
from .steps import BY_NAME


@dataclass
class Choice:
    step: str | None
    source: str


@dataclass
class Draft:
    message: str
    source: str


def template_message(ctx: dict) -> str:
    return (
        f"Order {ctx['order_id']} is confirmed. Invoice {ctx['invoice_id']} for "
        f"${ctx['total_cents'] / 100:,.2f} has been posted. Thank you for your business."
    )


class PolicyChooser:
    uses_model = False
    """Deterministic default: first verified step in catalogue order."""

    def choose(self, ctx: dict, allowed: list[str]) -> Choice:
        return Choice(allowed[0], "policy")

    def draft(self, ctx: dict) -> Draft:
        return Draft(template_message(ctx), "template")


class ScriptedChooser(PolicyChooser):
    """Test and eval double: proposes fixed (possibly illegal) steps and drafts."""

    def __init__(self, step: str | None = None, message: str | None = None):
        self.step, self.message = step, message

    def choose(self, ctx: dict, allowed: list[str]) -> Choice:
        return (
            Choice(self.step, "scripted") if self.step is not None else super().choose(ctx, allowed)
        )

    def draft(self, ctx: dict) -> Draft:
        return Draft(self.message, "scripted") if self.message else super().draft(ctx)


CHOOSE_SYSTEM = (
    "You pick the next step of a fixed order-processing workflow. "
    "Reply with exactly one step name from the allowed list and nothing else."
)
DRAFT_SYSTEM = (
    "You write one short, plain sentence confirming an invoice to a customer. No links, no markup."
)


class LLMChooser(PolicyChooser):
    uses_model = True

    def __init__(self, visitor: str = ""):
        self.visitor = visitor
        self.last_source = ""

    def choose(self, ctx: dict, allowed: list[str]) -> Choice:
        prompt = (
            f"Order {ctx['order_id']}, total ${ctx['total_cents'] / 100:,.2f}.\n"
            f"Done: {', '.join(ctx['done']) or 'nothing'}.\n"
            f"Allowed next: {', '.join(allowed)}.\nNext step:"
        )
        try:
            reply = llm.chat(CHOOSE_SYSTEM, prompt, 10, self.visitor)
        except llm.Unavailable as e:
            return Choice(None, f"policy (model unavailable: {e})")
        names = "|".join(sorted(BY_NAME, key=len, reverse=True))
        m = re.search(names, reply.text.lower().replace(" ", "_"))
        return Choice(m.group(0) if m else "", f"model {reply.source}")

    def draft(self, ctx: dict) -> Draft:
        prompt = (
            f"Order {ctx['order_id']}, invoice {ctx['invoice_id']}, "
            f"total ${ctx['total_cents'] / 100:,.2f}. Mention the invoice id."
        )
        try:
            reply = llm.chat(DRAFT_SYSTEM, prompt, 48, self.visitor)
        except llm.Unavailable as e:
            return Draft(template_message(ctx), f"template (model unavailable: {e})")
        text = " ".join(reply.text.split())
        return Draft(text, f"model {reply.source}")
