"""Free-form questions: retrieve, let the model propose, and let code decide whether it may be shown."""

import re

from . import gateway
from .ingest import Page, norm
from .redact import redact
from .retrieve import search, tokens
from .terms import MONTH, TERMS, catalog, resolve

SYSTEM = (
    "You read excerpts from project contracts. Answer only from the excerpts. "
    'Reply with one line of JSON: {"found": true, "answer": "<the fact, in words copied from the quote, never yes or no>", "source": "S1", '
    '"quote": "<the exact sentence copied from that excerpt>"} or {"found": false} if the excerpts do not say.'
)


def figures(text: str) -> set[str]:
    text = text.replace(",", "")
    return set(re.findall(r"\d+(?:\.\d+)?", text)) | set(re.findall(MONTH, text))


def verify(pages: tuple[Page, ...], question: str, proposal: dict, shown: list[Page]) -> list[dict]:
    """Every check must pass for an answer to reach the reader."""
    quote, answer = norm(str(proposal.get("quote", ""))), str(proposal.get("answer", ""))
    m = re.fullmatch(r"S(\d+)", str(proposal.get("source", "")))
    idx = int(m.group(1)) - 1 if m else -1
    page = shown[idx] if 0 <= idx < len(shown) else None
    checks = [{"check": "cites a page that was retrieved", "ok": page is not None}]
    in_page = bool(page and len(quote) > 15 and quote.rstrip(".").casefold() in redact(page.text)[0].casefold())
    checks.append({"check": "quote appears word for word on that page", "ok": in_page})
    extra = figures(answer) - figures(quote)
    checks.append({"check": "every number and month in the answer is in the quote", "ok": bool(answer) and not extra})
    invented = set(tokens(answer)) - set(tokens(quote)) - set(tokens(question))
    bare = answer.strip(" .").lower() in {"", "yes", "no", "true", "false"}
    checks.append({"check": "the answer states a fact using words from the quote", "ok": not bare and not invented})
    overlap = set(tokens(question)) & set(tokens(quote))
    checks.append({"check": "quote is about what was asked", "ok": bool(overlap)})
    stale = ""
    if page:
        meta = catalog(pages)[page.doc]
        if not meta["executed"]:
            stale = f"{page.doc} is not signed"
        for t in TERMS:
            if t.family == meta["family"] and re.search(t.pattern, quote):
                gov = resolve(pages, t.key)["citation"]
                if gov and gov["doc"] != page.doc:
                    stale = f"superseded by {gov['doc']} page {gov['page']}"
    checks.append({"check": "clause still governs" + (f" ({stale})" if stale else ""), "ok": not stale})
    return checks


def ask(pages: tuple[Page, ...], question: str, visitor: str = "", llm=gateway.chat) -> dict:
    shown = [p for _, p in search(pages, question, k=2)]
    blocks, redactions = [], {}
    for i, p in enumerate(shown, 1):
        text, counts = redact(p.text)
        for key, n in counts.items():
            redactions[key] = redactions.get(key, 0) + n
        blocks.append(f"S{i} ({p.doc} page {p.number}): {text}")
    prompt = "\n".join(blocks) + f"\nQuestion: {redact(question)[0]}"
    out = {"question": question, "retrieved": [{"doc": p.doc, "page": p.number} for p in shown],
           "sent_to_model": prompt, "redactions": redactions, "checks": [], "proposal": None,
           "tier": "none", "label": "", "status": "abstain", "answer": None, "citation": None,
           "reason": "no page in the signed documents matches the question"}
    if not shown:
        return out
    try:
        reply = llm(SYSTEM, prompt, visitor, max_tokens=120)
    except gateway.GatewayError as e:
        out["reason"] = f"model unavailable: {e}. Routed to an expert."
        return out
    out.update(tier=reply["tier"], label=reply["label"])
    proposal = gateway.first_json(reply["text"])
    if not proposal:
        out["reason"] = "the model reply was not readable. Routed to an expert."
        return out
    out["proposal"] = proposal
    if not proposal.get("found"):
        out["reason"] = "the model found no support in the retrieved pages. Routed to an expert."
        return out
    out["checks"] = verify(pages, question, proposal, shown)
    failed = [c["check"] for c in out["checks"] if not c["ok"]]
    if failed:
        out.update(status="blocked", reason="blocked before it reached a reader: " + "; ".join(failed))
        return out
    page = shown[int(proposal["source"][1:]) - 1]
    out.update(status="answered", answer=proposal["answer"], reason="",
               citation={"doc": page.doc, "page": page.number, "quote": norm(proposal["quote"])})
    return out
