"""One orchestration: ask the model, verify, fall back to the deterministic advisor, and say
honestly which happened."""

from __future__ import annotations

from qtune import advisor, db, llm
from qtune import verify as verify_mod
from qtune.cases import Case
from qtune.verify import Rejected, verify


def _tier(r: dict) -> str:
    return f"{r['tier']}: {r['model']}" + (f" ({r['label']})" if r["label"] else "")


def tune(base, case: Case, use_model: bool, visitor: str = "") -> dict:
    det = advisor.deterministic(case)
    out: dict = {"case": case.id, "deterministic": None, "model": None, "chosen": None,
                 "abstain": not det["index"] and not det["rewrite_sql"]}
    if out["abstain"]:
        con = db.copy(base)
        out["plan"] = verify_mod.plan_lines(con, case.sql, case.params)
        out["deterministic"] = {"proposal": det, "result": None,
                                "reason": "the query already uses an index; nothing to change"}
        return out
    try:
        out["deterministic"] = {"proposal": det, "result": verify(base, case, det)}
    except Rejected as exc:
        out["deterministic"] = {"proposal": det, "result": None, "reason": str(exc)}
    if use_model:
        try:
            m = advisor.ask_model(base, case, visitor)
            entry = {"proposal": m["proposal"], "raw": m["raw"], "tier": _tier(m)}
            try:
                entry["result"] = verify(base, case, m["proposal"])
                out["chosen"] = "model"
                entry["label"] = f"Proposed by {_tier(m)}; verified by running it."
            except Rejected as exc:
                entry.update(result=None, reason=str(exc),
                             label=f"Model proposal from {_tier(m)} rejected: {exc}. "
                                   "Showing the deterministic advisor's answer.")
            out["model"] = entry
        except (llm.GatewayUnavailable, ValueError) as exc:
            out["model"] = {"proposal": None, "result": None, "reason": str(exc),
                            "label": f"No usable model answer ({exc}). Showing the "
                                     "deterministic advisor's answer."}
    if out["chosen"] is None and out["deterministic"]["result"]:
        out["chosen"] = "deterministic"
    return out
