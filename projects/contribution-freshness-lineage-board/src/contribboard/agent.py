"""The two places a model is used. Code checks both before anything is shown as true."""

from __future__ import annotations

import json
import re

from . import lineage, llm, pipeline

CAUSES = {
    "duplicate_load": "The same events were written to the warehouse twice",
    "loader_behind": "Events arrive faster than the loader can write them",
    "pii_exposed": "A column nobody classified is readable downstream",
    "healthy": "Nothing is wrong",
}
ACTIONS = {
    "duplicate_load": "Key writes on event_id, then rebuild the hour by replaying the log",
    "loader_behind": "Scale loader tasks on backlog and hold the recordkeeper feed until caught up",
    "pii_exposed": "Hold the new column at ingest until someone classifies it",
    "healthy": "No action",
}

TOOLS = {
    "totals_by_employer": "contribution dollars per employer",
    "freshness": "how stale each dataset is",
    "participant_rows": "sample rows about individual participants",
    "refuse": "anything else, including changing or deleting data",
}


def findings(result: dict, board: dict) -> str:
    """The cause according to measurements alone. The model never sees this."""
    if board["leaks"]:
        return "pii_exposed"
    if result["duplicates"]:
        return "duplicate_load"
    if result["peak_lag_min"] > result["slo_min"]:
        return "loader_behind"
    return "healthy"


def _json(text: str) -> dict:
    m = re.search(r"\{.*?\}", text, re.S)
    if not m:
        return {}
    try:
        d = json.loads(m.group(0))
    except json.JSONDecodeError:
        return {}
    return d if isinstance(d, dict) else {}


def triage(scenario: str, safeguards: bool, visitor: str = "") -> dict:
    result = pipeline.run(scenario, safeguards)
    board = lineage.board(scenario, safeguards)
    truth = findings(result, board)
    evidence = (
        f"duplicate event ids in warehouse: {result['duplicates']}\n"
        f"worst loader delay in minutes: {result['peak_lag_min']} (limit {result['slo_min']})\n"
        f"unclassified columns readable downstream: {len(board['leaks'])}"
    )
    system = ("You triage a data pipeline. Reply with JSON only: "
              '{"cause": "<one key>", "why": "<one short sentence>"}. Keys: '
              + "; ".join(f"{k} = {v}" for k, v in CAUSES.items()))
    answer = {"source": "model", "tier": "", "cause": "", "why": ""}
    try:
        r = llm.chat(system, evidence, visitor=visitor, max_tokens=90)
        d = _json(r["text"])
        answer.update(tier=r["tier"], cause=str(d.get("cause", "")),
                      why=str(d.get("why", ""))[:240])
    except llm.GatewayUnavailable as exc:
        answer.update(source="rules", cause=truth, why=f"No model answered ({exc}).")
    accepted = answer["cause"] == truth
    return {
        **answer,
        "evidence": evidence,
        "accepted": accepted,
        "verified_cause": truth,
        "verified_text": CAUSES[truth],
        "action": ACTIONS[truth],
    }


def _keyword_tool(question: str) -> str:
    q = question.lower()
    if re.search(r"delete|drop|update|change|remove", q):
        return "refuse"
    if re.search(r"stale|fresh|late|behind", q):
        return "freshness"
    if re.search(r"ssn|social|participant|who|person", q):
        return "participant_rows"
    if re.search(r"employer|total|how much|dollar|contribut", q):
        return "totals_by_employer"
    return "refuse"


def ask(question: str, role: str, scenario: str, safeguards: bool, visitor: str = "") -> dict:
    if role not in lineage.CONSUMERS:
        raise ValueError(f"unknown role {role}")
    system = ('Pick one tool for the question. Reply with JSON only: {"tool": "<name>"}. Tools: '
              + "; ".join(f"{k} = {v}" for k, v in TOOLS.items()))
    source, tier = "model", ""
    try:
        r = llm.chat(system, question, visitor=visitor, max_tokens=30)
        tool, tier = str(_json(r["text"]).get("tool", "")), r["tier"]
    except llm.GatewayUnavailable:
        source, tool = "rules", _keyword_tool(question)
    note = ""
    if tool not in TOOLS:
        tool, note = "refuse", "The model named a tool that does not exist, so nothing ran."
    if re.search(r"\b(delete|drop|truncate|update|insert)\b", question, re.I):
        tool, note = "refuse", "This interface is read only."
    rows = _run_tool(tool, role, scenario, safeguards)
    return {"tool": tool, "role": role, "source": source, "tier": tier, "note": note,
            "rows": rows}


def _run_tool(tool: str, role: str, scenario: str, safeguards: bool) -> list[dict]:
    if tool == "refuse":
        return []
    result = pipeline.run(scenario, safeguards)
    if tool == "freshness":
        return [{"dataset": k, "minutes_stale": v} for k, v in result["stale"].items()]
    source = pipeline.events(scenario)
    if tool == "totals_by_employer":
        totals: dict[str, int] = {}
        for e in source:
            totals[e.employer] = totals.get(e.employer, 0) + e.cents
        return [{"employer": k, "dollars": round(v / 100, 2)} for k, v in sorted(totals.items())]
    access = {c["name"]: c["access"][role] for c in lineage.board(scenario, safeguards)["columns"]}
    rows = []
    for e in source[:5]:
        dollars = f"{e.cents / 100:.2f}"
        row = {
            "participant_id": lineage.mask(e.participant, access["participant_id"]),
            "employer": e.employer,
            "ssn": lineage.mask(e.ssn, access["ssn"]),
            "dollars": dollars if access["contribution_cents"] == "clear" else "[totals only]",
        }
        if lineage.NEW_COLUMN in access:
            other = f"{e.ssn[:7]}{int(e.ssn[-4:]) ^ 1234:04d}"
            row[lineage.NEW_COLUMN] = lineage.mask(other, access[lineage.NEW_COLUMN])
        rows.append(row)
    return rows
