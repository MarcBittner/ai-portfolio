"""The model's part: explain the measured findings, propose one SQL fix, draft the note."""

from __future__ import annotations

import re

from . import llm
from .changes import PREMIUM, Change

SYSTEM = (
    "You repair Postgres changes behind a PostgREST API. Reply with three lines and nothing else.\n"
    "CAUSE: <why the change caused the findings, one sentence>\n"
    "FIX: <one SQL statement taken from the repair patterns, with real names>\n"
    "NOTE: <impact and next step for the weekly update, two sentences>"
)

# The runbook: only the entries that match the measured findings go into the prompt.
PLAYBOOK = {
    "access": ["A view skips row level security unless told otherwise: "
               "ALTER VIEW view_name SET (security_invoker = true)"],
    "breaking": ["Clients still select a renamed column, so rename it back: "
                 "ALTER TABLE table_name RENAME COLUMN new_name TO old_name"],
    "data": ["A refactored view changed computed values, so put the original expression back: "
             "CREATE OR REPLACE VIEW view_name WITH (security_invoker = true) AS "
             "SELECT id, agency_id, original_expression AS column_name FROM table_name"],
    "latency": ["If the change dropped an index, create it again: "
                "CREATE INDEX index_name ON table_name (first_column, second_column DESC)",
                "If the change altered a policy, compare the bare column so the index is used: "
                "ALTER POLICY policy_name ON table_name "
                "USING (column = (SELECT current_agency()))"],
}

MAX_TOKENS = 200

# Only statement shapes that can repair a gate finding; anything else is not run.
ALLOWED = re.compile(
    r"^(CREATE (UNIQUE )?INDEX|ALTER VIEW|ALTER POLICY|ALTER TABLE \w+ RENAME COLUMN|"
    r"CREATE OR REPLACE VIEW)\b", re.IGNORECASE)
FORBIDDEN = re.compile(r"pg_|dblink|\bcopy\b|\bgrant\b|\brole\b|set_config|disable|owner",
                       re.IGNORECASE)


def prompt(change: Change, gate: dict) -> str:
    # Timings and which reads crossed the threshold vary run to run; leaving them out keeps
    # each change's prompt identical, so the gateway can serve it from cache.
    findings = "\n".join(sorted(
        f"- {f['kind']} on request {f['request']}: {f['detail']}"
        for f in gate["findings"] if f["kind"] != "latency"))
    if any(f["kind"] == "latency" for f in gate["findings"]):
        findings += "\n- latency: reads of an agency's quotes became several times slower"
    kinds = {f["kind"] for f in gate["findings"]}
    # An access leak outranks the rows that changed because of it.
    first = next((k for k in ("access", "breaking", "data", "latency") if k in kinds), "")
    patterns = "\n".join(f"- {entry}" for entry in PLAYBOOK.get(first, []))
    return (
        "Schema before the change: quotes(id, agency_id, status, risk_tier, address, "
        "base_premium, wind_load, created_at); indexes quotes_pkey (id) and quotes_agency_created "
        "(agency_id, created_at DESC); view quote_report over quotes; view quote_prices(id, "
        f"agency_id, premium) where premium = {PREMIUM}; policy own_quotes: agency_id = "
        "(SELECT current_agency()). Quote lists filter by agency_id and sort by created_at.\n"
        f"Change applied:\n{change.up}\nFindings:\n{findings.strip()}\n"
        f"Repair patterns:\n{patterns}"
    )


def parse(text: str) -> dict:
    out = {"cause": "", "fix": "", "note": ""}
    key = "cause"  # small models often drop the first label
    text = re.sub(r"\s+(FIX|NOTE):", r"\n\1:", text.replace("**", ""))
    for line in text.splitlines():
        match = re.match(r"\s*(CAUSE|FIX|NOTE)\s*:\s*(.*)", line, re.IGNORECASE)
        if match:
            key = match.group(1).lower()
            out[key] = match.group(2)
        elif key and not line.strip().startswith("```"):
            out[key] += "\n" + line
    out = {k: v.strip().strip("`").strip() for k, v in out.items()}
    out["fix"] = out["fix"].removeprefix("sql").strip().split(";")[0].strip()
    return out


def runnable(fix: str) -> str:
    """Empty when the statement may be run, else the reason it may not."""
    if not fix:
        return "the model gave no SQL statement"
    if not ALLOWED.match(" ".join(fix.split())):
        return "not an index, view, policy or rename statement"
    if FORBIDDEN.search(fix) or "--" in fix or "/*" in fix or "\\" in fix:
        return "uses a construct the gate refuses to run"
    return ""


def ask(change: Change, gate: dict, visitor: str) -> dict:
    try:
        reply = llm.chat(SYSTEM, prompt(change, gate), visitor=visitor, max_tokens=MAX_TOKENS)
    except llm.GatewayUnavailable as exc:
        return {"available": False, "reason": str(exc)[:200], "cause": "", "fix": "", "note": ""}
    return {"available": True, "tier": reply["tier"], "model": reply["model"],
            "label": reply["label"], **parse(reply["text"])}
