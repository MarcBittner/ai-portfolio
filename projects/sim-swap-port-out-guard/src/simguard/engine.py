"""One run: the deterministic analyst answers, the shared small model may propose instead,
and code verifies whichever proposal is shown. The UI says which one happened."""

from __future__ import annotations

import json
import re

from simguard import domain, llm
from simguard.domain import Rejected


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


def check(case: dict, proposal: dict) -> dict:
    result = domain.verify(case, proposal)
    result["plan"] = domain.plan(case, proposal, result)
    return result


def run(case: dict, use_model: bool, visitor: str = "") -> dict:
    det = domain.deterministic(case)
    out: dict = {"case": case["id"], "deterministic": None, "model": None, "chosen": None,
                 "abstain": det is None}
    if det is None:
        out["deterministic"] = {"proposal": None, "result": None,
                                "reason": domain.ABSTAIN.get(case["id"], "nothing to change")}
        return out
    try:
        out["deterministic"] = {"proposal": det, "result": check(case, det)}
    except Rejected as exc:
        out["deterministic"] = {"proposal": det, "result": None, "reason": str(exc)}
    if use_model:
        try:
            system, user = domain.prompt(case)
            r = llm.chat(system, user, visitor, max_tokens=domain.MAX_TOKENS)
            proposal = parse_json(r["text"])
            entry = {"proposal": proposal, "raw": r["text"], "tier": _tier(r)}
            try:
                entry["result"] = check(case, proposal)
                out["chosen"] = "model"
                entry["label"] = f"Proposed by {_tier(r)}; verified by code."
            except Rejected as exc:
                entry.update(result=None, reason=str(exc),
                             label=f"Model proposal from {_tier(r)} rejected: {exc}. "
                                   "Showing the deterministic answer.")
            out["model"] = entry
        except (llm.GatewayUnavailable, ValueError) as exc:
            out["model"] = {"proposal": None, "result": None, "reason": str(exc),
                            "label": f"No usable model answer ({exc}). "
                                     "Showing the deterministic answer."}
    if out["chosen"] is None and out["deterministic"]["result"]:
        out["chosen"] = "deterministic"
    return out
