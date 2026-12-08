"""Reviewer summary. The model drafts; every dollar figure it states must be one code computed."""

import re

from . import llm
from .data import usd

MONEY = re.compile(r"\$\s?([\d,]+(?:\.\d{1,2})?)")


def allowed_figures(result: dict) -> set[str]:
    nums = {usd(v) for v in result["figures"].values()}
    for f in result["findings"]:
        for v in f["evidence"].values():
            if isinstance(v, int):
                nums.add(usd(v))
    return nums


def template(result: dict) -> str:
    fig = result["figures"]
    n = len(result["findings"])
    if result["decision"] == "approve":
        return f"No discrepancies found. Payment due is ${usd(fig['payment_due'])}."
    codes = sorted({f["check"] for f in result["findings"]})
    return (f"{n} finding(s) ({', '.join(codes)}). Computed payment due is "
            f"${usd(fig['payment_due'])}; the application claims ${usd(fig['claimed_due'])}.")


def check_text(text: str, allowed: set[str]) -> tuple[bool, list[str]]:
    bad = [m for m in MONEY.findall(text) if m not in allowed and f"{m}.00" not in allowed]
    return (not bad, bad)


def summarize(result: dict, visitor: str = "") -> dict:
    facts = "; ".join(f"{f['where']}: {f['message']}" for f in result["findings"][:6]) or "no findings"
    fig = result["figures"]
    prompt = (f"Decision: {result['decision']}. Computed payment due: ${usd(fig['payment_due'])}. "
              f"Findings: {facts}\nWrite two plain sentences for the project accountant. "
              "Use only the dollar amounts given.")
    try:
        rep = llm.chat("You summarise pay-application reviews for a construction accountant.",
                       prompt, max_tokens=60, visitor=visitor)
    except llm.Unavailable as e:
        return {"text": template(result), "by": "template", "note": f"model unavailable ({e})"}
    ok, bad = check_text(rep.text, allowed_figures(result))
    if not ok:
        return {"text": template(result), "by": "template",
                "note": f"model stated figure(s) code did not compute: {', '.join(bad)}; replaced ({rep.source})"}
    return {"text": rep.text.strip(), "by": "model", "note": rep.source}
