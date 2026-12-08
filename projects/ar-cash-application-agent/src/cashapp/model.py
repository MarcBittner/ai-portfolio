"""The two places a model is used. Both are advisory and code-checked."""

import re

from . import llm
from .match import cents

PICK_SYSTEM = (
    "You match a customer's payment note to one of several invoices. Answer with the single letter of the "
    "best match and nothing else."
)
NOTE_SYSTEM = (
    "You write a short note (two sentences at most) from a supplier's accounts-receivable team to a contractor about a payment. "
    "Plain, polite, no greeting. Use only the dollar figures you are given."
)
MONEY_RE = re.compile(r"\$[\d,]+(?:\.\d{2})?")


def make_picker(visitor: str):
    def pick(solutions: list[list[dict]], text: str) -> dict | None:
        letters = "ABCDEFGH"[: len(solutions)]
        opts = "\n".join(f"{letters[k]}: " + "; ".join(f"{i['id']} {i['job']} - {i['description']}" for i in s) for k, s in enumerate(solutions))
        try:
            reply = llm.chat(PICK_SYSTEM, f"Payment note: {text}\nInvoices:\n{opts}\nLetter:", max_tokens=4, visitor=visitor)
        except llm.Unavailable:
            return None
        m = re.search(r"[A-H]", reply.text.upper())
        if not m or m.group() not in letters:
            return None
        return {"index": letters.index(m.group()), "how": reply.source}

    return pick


def template_note(p: dict) -> str:
    codes = {f["code"] for f in p["flags"]}
    if "UNEARNED_DISCOUNT" in codes:
        return (f"We applied your payment of {cents(p['applied'])}. The prompt-pay discount does not apply because the invoice was paid "
                "after the discount window, so the remaining balance is still open.")
    if "OVERPAYMENT" in codes:
        return (f"We received {cents(p['applied'] + p['unapplied'])}, which is {cents(p['unapplied'])} more than the invoices you listed. "
                "Tell us whether to credit it to your account or refund it.")
    if "SHORT_PAY" in codes:
        return f"We applied your payment of {cents(p['applied'])}, which is less than the invoices you listed. Please confirm the difference or send the balance."
    return f"We received your payment of {cents(p['applied'] + p['unapplied'])}. Please reply with the invoice numbers it should be applied to."


def draft_note(p: dict, visitor: str) -> dict:
    """The model phrases it; every dollar figure in its answer must be one code computed, else the template is used."""
    allowed = {v for v in (p["applied"], p["unapplied"], p["applied"] + p["unapplied"], p["discounts"]) if v}
    allowed |= {ln["balance"] for ln in p["lines"]}
    facts = "; ".join(f["message"] for f in p["flags"]) or "payment needs confirmation"
    prompt = f"Customer: {p['customer_name']}\nApplied: {cents(p['applied'])}\nIssue: {facts}\nNote:"
    try:
        reply = llm.chat(NOTE_SYSTEM, prompt, max_tokens=60, visitor=visitor)
    except llm.Unavailable as e:
        return {"text": template_note(p), "by": f"template (model unavailable: {e})"}
    text = reply.text.strip()
    stray = [m for m in MONEY_RE.findall(text) if round(float(m[1:].replace(",", "")) * 100) not in allowed]
    if not text or stray:
        return {"text": template_note(p), "by": f"template (model figures {stray or 'empty'} rejected)"}
    return {"text": text, "by": reply.source}
