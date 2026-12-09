"""The model's part: explain the measured findings, propose one SQL fix, draft the note."""

from __future__ import annotations

import re

from . import llm
from .changes import Change

SYSTEM = (
    "You review Postgres changes behind a PostgREST API. Tables have row level security.\n"
    "Facts: a view ignores the caller's row level security unless it is set with "
    "(security_invoker = true). A policy should compare the column to (SELECT current_org()) "
    "with no casts, so an index can be used. Clients break when a column they select is renamed. "
    "A filter plus sort needs a matching composite index.\n"
    "Answer in exactly three lines:\n"
    "CAUSE: one sentence saying why the change caused the findings.\n"
    "FIX: exactly one statement, starting ALTER or CREATE INDEX, that repairs it and keeps "
    "what the change was for. Never DROP.\n"
    "NOTE: two plain sentences for the weekly update: impact and next step."
)

MAX_TOKENS = 180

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
        findings += "\n- latency: reads of an organisation's tickets became several times slower"
    return (
        "Schema: tickets(id, org_id, status, priority, subject, created_at); view ticket_report "
        "over tickets. Policy own_tickets: org_id = (SELECT current_org()). Inbox queries filter "
        "by org_id and sort by created_at DESC.\n"
        f"Change applied:\n{change.up}\nFindings:\n{findings.strip()}"
    )


def parse(text: str) -> dict:
    out = {"cause": "", "fix": "", "note": ""}
    key = ""
    for line in text.replace("**", "").splitlines():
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
