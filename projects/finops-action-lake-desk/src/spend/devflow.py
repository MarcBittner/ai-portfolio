"""Pull request cost review: parse resources added in a diff, price them, and let a model suggest a cheaper shape that code re-prices."""

from __future__ import annotations

import math
import re

from . import engine, llm

LINE = re.compile(r"^\+\s*sku=(?P<sku>[\w-]+)\s+quantity=(?P<qty>\d+(?:\.\d+)?)(?:\s+hours=(?P<hours>\d+(?:\.\d+)?))?\s*$")


def parse_diff(diff: str) -> list[dict]:
    out = []
    for n, line in enumerate(diff.splitlines(), 1):
        if not line.startswith("+") or line.startswith("+++"):
            continue
        m = LINE.match(line)
        if not m:
            raise ValueError(f"line {n}: expected '+ sku=<sku> quantity=<n> [hours=<n>]'")
        item = {"sku": m["sku"], "quantity": float(m["qty"])}
        if m["hours"]:
            item["hours"] = float(m["hours"])
        out.append(item)
    if not out:
        raise ValueError("no added resource lines found")
    return out


def affordable_quantity(res: dict) -> int:
    top = max(res["lines"], key=lambda x: x["monthly"])
    unit = top["monthly"] / top["quantity"] if top["quantity"] else 0
    if unit <= 0:
        return 0
    others = res["monthly_delta"] - top["monthly"]
    room = max(res["headroom"] - others, 0) * 0.5
    return max(0, math.floor(room / unit))


def review(store: engine.Store, team: str, diff: str, visitor: str = "") -> dict:
    res = engine.change_check(store, team, parse_diff(diff))
    top = max(res["lines"], key=lambda x: x["monthly"])
    fit = affordable_quantity(res)
    suggestion = None
    if res["verdict"] != "pass" and 0 < fit < top["quantity"]:
        retest = engine.change_check(store, team, [{"sku": top["sku"], "quantity": fit}])
        suggestion = {"sku": top["sku"], "quantity": fit, "monthly": retest["monthly_delta"], "verdict": retest["verdict"]}
    fallback = f"Adds ${res['monthly_delta']:,.0f} a month, verdict {res['verdict']}."
    prompt = None
    if suggestion:
        fallback += f" Start with {fit} x {top['sku']} (${suggestion['monthly']:,.0f} a month) and add more after the next forecast."
        prompt = (f"Pull request adds {top['quantity']:g} x {top['sku']}, ${res['monthly_delta']:,.0f} a month, verdict {res['verdict']}. "
                  f"A smaller first step of {fit} x {top['sku']} costs ${suggestion['monthly']:,.0f} a month. Write a two-sentence review comment recommending it.")
    elif res["verdict"] != "pass":
        room = (f"is forecast ${-res['headroom']:,.0f} over budget before this change is counted" if res["headroom"] < 0
                else f"has only ${res['headroom']:,.0f} of forecast headroom")
        fallback += f" {team} {room}, so hold this change until finance raises the budget or other spend is removed."
        prompt = (f"Pull request adds {top['quantity']:g} x {top['sku']}, ${res['monthly_delta']:,.0f} a month, verdict {res['verdict']}. "
                  f"The {team} team {room}. Write a two-sentence review comment asking to hold the change until finance raises the budget or other spend is removed.")
    comment = {"text": fallback, "source": "rule-based", "note": "model not used"}
    if prompt:
        try:
            r = llm.chat("You are a FinOps reviewer in a code review. Use only the figures given.", prompt, visitor, 90)
            known = [res["monthly_delta"], suggestion["monthly"] if suggestion else abs(res["headroom"])]
            nums = [float(n.replace(",", "")) for n in re.findall(r"\$\s?([\d,]+(?:\.\d+)?)", r["text"])]
            if all(any(abs(v - k) <= max(0.5, 0.01 * k) for k in known) for v in nums):
                comment = {"text": r["text"].strip(), "source": "model", "tier": r["tier"], "label": r["label"], "note": "figures checked against the price table"}
            else:
                comment["note"] = "model cited figures not in the price table; replaced"
        except llm.GatewayUnavailable as exc:
            comment["note"] = f"model unavailable: {exc}"
    return {**res, "suggestion": suggestion, "comment": comment}
