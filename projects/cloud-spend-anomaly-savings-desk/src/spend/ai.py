"""Model steps. The model writes words and proposes an action; code verifies every number and every tool call."""

from __future__ import annotations

import json
import re

from . import llm

TOOLS = {"open_followup": {"assignee"}, "propose_optimization": {"rec_id"}, "tighten_alert": {"team", "threshold_pct"}}
SYSTEM = "You are a cloud FinOps analyst. Be brief and use only the figures you are given."


def facts(a: dict) -> str:
    return (f"Team {a['team']}, service {a['service']}: daily cost rose from ${a['baseline_daily']:,.0f} to ${a['latest_daily']:,.0f} "
            f"since {a['since']}. Excess so far ${a['excess']:,.0f}. Main driver: {a['top_sku']} ({a['top_sku_share']}% of the excess).")


def explain(a: dict, visitor: str = "") -> dict:
    rule = (f"{a['top_sku']} drives {a['top_sku_share']}% of the ${a['excess']:,.0f} excess since {a['since']}: "
            f"daily spend went from ${a['baseline_daily']:,.0f} to ${a['latest_daily']:,.0f}. "
            "Check for a runaway job, a changed default or traffic that moved.")
    try:
        r = llm.chat(SYSTEM, facts(a) + "\nIn two sentences say what likely happened and what to check first.", visitor, 90)
    except llm.GatewayUnavailable as exc:
        return {"text": rule, "source": "rule-based", "note": f"model unavailable: {exc}"}
    bad = [n for n in re.findall(r"\$\s?([\d,]+(?:\.\d+)?)", r["text"]) if not _known(n, a)]
    if bad:
        return {"text": rule, "source": "rule-based", "note": f"model text cited figures not in the data ({', '.join(bad)}); replaced"}
    return {"text": r["text"].strip(), "source": "model", "tier": r["tier"], "label": r["label"], "note": "figures checked against the data"}


def _known(num: str, a: dict) -> bool:
    try:
        v = float(num.replace(",", ""))
    except ValueError:
        return False
    allowed = [a["baseline_daily"], a["latest_daily"], a["excess"], a["top_sku_excess"]]
    return any(abs(v - x) <= max(1.0, 0.01 * x) for x in allowed)


def check_proposal(p: dict, recs: dict, teams: dict, a: dict) -> str | None:
    tool, args = p.get("tool"), p.get("args")
    if tool not in TOOLS or not isinstance(args, dict):
        return f"unknown tool {tool!r}"
    if set(args) != TOOLS[tool]:
        return f"{tool} needs exactly {sorted(TOOLS[tool])}"
    if tool == "open_followup" and args["assignee"] != a["owner"]:
        return f"assignee must be the cost owner {a['owner']}"
    if tool == "propose_optimization" and (args["rec_id"] not in recs or recs[args["rec_id"]]["team"] != a["team"]):
        return "optimization is not one of this team's recommendations"
    if tool == "tighten_alert":
        if args["team"] not in teams or args["team"] != a["team"]:
            return "alert team must be the anomaly's team"
        if not isinstance(args["threshold_pct"], int | float) or not 50 <= args["threshold_pct"] <= 100:
            return "threshold_pct must be between 50 and 100"
    return None


def deterministic_proposal(a: dict, recs: dict) -> dict:
    rid = next((r["id"] for r in recs.values() if r["team"] == a["team"] and r["sku"] == a["top_sku"]), None)
    if rid:
        return {"tool": "propose_optimization", "args": {"rec_id": rid}, "reason": f"{a['top_sku']} is the main driver; a saving is already identified."}
    return {"tool": "open_followup", "args": {"assignee": a["owner"]}, "reason": "No saving is identified; the cost owner should explain it."}


def propose(a: dict, recs: dict, teams: dict, visitor: str = "") -> dict:
    prompt = (facts(a) + "\nChoose one tool. Reply with JSON only: {\"tool\": ..., \"args\": {...}, \"reason\": ...}. Tools: "
              "open_followup{assignee}, propose_optimization{rec_id}, tighten_alert{team, threshold_pct}. "
              f"Cost owner: {a['owner']}. Recommendations for this team: "
              + "; ".join(f"{r['id']}={r['action']}" for r in recs.values() if r["team"] == a["team"]))
    fallback = deterministic_proposal(a, recs)
    try:
        r = llm.chat(SYSTEM, prompt, visitor, 120)
        m = re.search(r"\{.*\}", r["text"], re.S)
        p = json.loads(m.group(0)) if m else {}
    except (llm.GatewayUnavailable, ValueError) as exc:
        return {"proposal": fallback, "source": "rule-based", "rejected": None, "note": f"model unavailable: {exc}"}
    err = check_proposal(p, recs, teams, a)
    if err:
        return {"proposal": fallback, "source": "rule-based", "rejected": {"model_proposal": p, "reason": err}, "note": "model proposal failed the check"}
    return {"proposal": {"tool": p["tool"], "args": p["args"], "reason": str(p.get("reason", ""))[:200]}, "source": "model", "tier": r["tier"], "label": r["label"], "rejected": None, "note": "tool call passed the check"}
