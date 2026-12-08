"""Design-review helper: a feature description becomes traits, traits become threats, and every required control is checked against the account state (or marked as needing evidence)."""

from __future__ import annotations

import re

from .aws import State
from .rules import evaluate

TRAITS = {
    "llm": r"\b(llm|model|assistant|copilot|chat|ai)\b",
    "tools": r"\b(tool|function[- ]call|agent|query|lookup|action)s?\b",
    "student-text": r"\b(student[- ]written|comments?|essays?|notes?|free[- ]text|survey responses?)\b",
    "multi-district": r"\b(multiple|every|all|each|cross)\b.{0,20}\bdistricts?\b|\bmulti[- ]tenant\b",
    "export": r"\b(export|csv|download|share|send|email|digest)\b",
    "third-party": r"\b(partner|vendor|third[- ]party|external|analytics)\b",
    "minors": r"\b(students?|children|kids|under 13|parents?)\b",
}


def _ctl_scope(s: State) -> tuple[bool, str]:
    bad = [f for f in evaluate(s) if f["rule"] == "iam-cross-district"]
    return not bad, "assistant role carries a district tag condition" if not bad else f"{bad[0]['resource']} reaches {', '.join(bad[0]['evidence']['districts_reachable'])} without a condition"


def _ctl_guard(s: State) -> tuple[bool, str]:
    g = s["aws_lambda_function.assistant"]["guardrail"]
    return g == "block", f"guardrail is '{g}'"


def _ctl_logs(s: State) -> tuple[bool, str]:
    bad = [f for f in evaluate(s) if f["rule"] == "llm-prompt-logs"]
    return not bad, "prompt logs redacted, encrypted, 30 days" if not bad else "; ".join(bad[0]["evidence"]["problems"])


def _ctl_tools(s: State) -> tuple[bool, str]:
    tools = s["aws_lambda_function.assistant"]["tools"]
    writes = [t for t in tools if t.split("_")[0] in ("update", "delete", "send", "export")]
    return not writes, f"{len(tools)} tools, all read-only" if not writes else f"write tools present: {', '.join(writes)}"


def _ctl_storage(s: State) -> tuple[bool, str]:
    bad = [f for f in evaluate(s) if f["rule"] in ("s3-student-encryption", "s3-public-exposure", "rds-student-data")]
    return not bad, "student stores encrypted and private" if not bad else f"{len(bad)} storage findings"


def _ctl_zero(s: State) -> tuple[bool, str]:
    z = s["aws_lambda_function.assistant"]["provider_zero_retention"]
    return z, "model provider set to zero retention" if z else "provider may retain prompts"


def _manual(text: str):
    return lambda s: (None, text)


LIBRARY = (
    {"id": "T1", "trait": "student-text", "needs": ("llm",), "stride": "Tampering", "threat": "Prompt injection: a student writes an instruction into a comment that the assistant reads for the teacher",
     "controls": [("C-guard", "Injection guardrail blocks flagged student text before the model", _ctl_guard), ("C-tools", "Assistant tools are read-only", _ctl_tools)]},
    {"id": "T2", "trait": "multi-district", "needs": ("llm", "tools"), "stride": "Information disclosure", "threat": "A hijacked or confused assistant reads another district's records",
     "controls": [("C-scope", "Credentials scoped to the asking district by session tag", _ctl_scope), ("C-store", "Student stores are encrypted and not public", _ctl_storage)]},
    {"id": "T3", "trait": "llm", "needs": (), "stride": "Information disclosure", "threat": "Student names in prompts persist in logs and leak later",
     "controls": [("C-logs", "Prompt logs redacted, customer key, short retention", _ctl_logs), ("C-zero", "Model provider keeps nothing and does not train on prompts", _ctl_zero)]},
    {"id": "T4", "trait": "export", "needs": (), "stride": "Information disclosure", "threat": "An export or digest sends student data to a place the district did not approve",
     "controls": [("C-store", "Student stores are encrypted and not public", _ctl_storage), ("C-approval", "Each export recipient is approved by the district", _manual("process control: attach the district's approval record"))]},
    {"id": "T5", "trait": "third-party", "needs": (), "stride": "Information disclosure", "threat": "A vendor receives more student data than its contract allows",
     "controls": [("C-dpa", "Data-sharing agreement names the vendor and the fields", _manual("process control: attach the signed agreement")), ("C-minimise", "Only the fields in the agreement are sent", _manual("process control: show the field list from the integration test"))]},
    {"id": "T6", "trait": "minors", "needs": ("llm",), "stride": "Repudiation", "threat": "No consent record for data about children under 13 used by an AI feature",
     "controls": [("C-consent", "School consent on file for the AI feature (COPPA)", _manual("process control: attach the consent record"))]},
)

SAMPLES = {
    "assistant": "Teacher insights assistant: an LLM chat for teachers across multiple districts. It uses tools to look up attendance and assignments and reads student comments and free-text survey responses to summarise what needs attention.",
    "digest": "Weekly parent digest: every Friday we export a CSV of attendance per student and email it to parents through an external email vendor.",
    "partner-export": "Analytics partner export: nightly we send assessment results for all districts to a third-party analytics vendor as a download.",
}


def traits_of(text: str) -> list[str]:
    return [t for t, rx in TRAITS.items() if re.search(rx, text, re.I)]


def review(text: str, state: State) -> dict:
    traits = traits_of(text)
    threats = []
    for t in LIBRARY:
        if t["trait"] not in traits or any(n not in traits for n in t["needs"]):
            continue
        ctrls = []
        for cid, label, fn in t["controls"]:
            ok, ev = fn(state)
            ctrls.append({"id": cid, "control": label, "status": "needs-evidence" if ok is None else "met" if ok else "gap", "evidence": ev})
        gaps = sum(c["status"] == "gap" for c in ctrls)
        threats.append({"id": t["id"], "stride": t["stride"], "threat": t["threat"], "controls": ctrls, "gaps": gaps})
    return {"traits": traits, "threats": threats, "gaps": sum(t["gaps"] for t in threats), "needs_evidence": sum(c["status"] == "needs-evidence" for t in threats for c in t["controls"])}
