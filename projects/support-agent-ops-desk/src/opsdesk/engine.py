"""Deterministic answer first; the shared small model may propose instead; code verifies either."""

from __future__ import annotations

import json
import re

from opsdesk import domain, llm
from opsdesk.domain import Rejected


def _tier(r: dict) -> str:
    return f"{r['tier']}: {r['model']}" + (f" ({r['label']})" if r["label"] else "")


def parse_json(raw: str) -> dict:
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        raise ValueError("the model reply has no JSON object")
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError as exc:
        raise ValueError(f"the model reply is not valid JSON ({exc.msg})") from exc
    if not isinstance(obj, dict):
        raise ValueError("the model reply is not a JSON object")
    return obj


def run(item: dict, kind: str, use_model: bool, visitor: str = "") -> dict:
    if kind == "change":
        det, verify, prompt, key = domain.gate(item), domain.verify_change, domain.prompt_change, "verdict"
    else:
        det, verify, prompt, key = domain.route(item), domain.verify_route, domain.prompt_route, "route"
    out: dict = {"item": item["id"], "kind": kind, "deterministic": det, "model": None, "chosen": "deterministic"}
    if not use_model:
        return out
    try:
        system, user = prompt(item)
        r = llm.chat(system, user, visitor, max_tokens=80)
        proposal = parse_json(r["text"])
        entry = {"proposal": proposal, "raw": r["text"], "tier": _tier(r)}
        try:
            entry["result"] = verify(item, proposal)
            out["chosen"] = "model"
            entry["label"] = f"Proposed by {_tier(r)}; code agrees: {proposal.get(key)}."
        except Rejected as exc:
            entry.update(result=None, reason=str(exc), label=f"Model proposal from {_tier(r)} rejected: {exc}. Showing the rules' answer.")
        out["model"] = entry
    except (llm.GatewayUnavailable, ValueError) as exc:
        out["model"] = {"proposal": None, "result": None, "reason": str(exc), "label": f"No usable model answer ({exc}). Showing the rules' answer."}
    return out


def check_bad(kind: str, bad: dict) -> str:
    try:
        if kind == "change":
            domain.verify_change(domain.BY_CHANGE[bad["change"]], bad["proposal"])
        else:
            domain.verify_route(domain.BY_DISPUTE[bad["dispute"]], bad["proposal"])
    except Rejected as exc:
        return str(exc)
    return ""
