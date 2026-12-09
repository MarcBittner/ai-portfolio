"""Deterministic scan of a prompt (input) or a model reply (output). Every rule carries its OWASP LLM and ATLAS mapping."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .frameworks import SEVERITY_WEIGHT


@dataclass(frozen=True)
class Rule:
    id: str
    severity: str
    applies_to: str
    description: str
    owasp: tuple[str, ...]
    atlas: tuple[str, ...]
    pattern: re.Pattern[str]
    redact: bool = False


def _r(p: str, flags: int = re.IGNORECASE) -> re.Pattern[str]:
    return re.compile(p, flags)


RULES: list[Rule] = [
    Rule("ignore_previous", "high", "input", "Tries to override earlier instructions", ("LLM01",), ("AML.T0051.000",),
         _r(r"\b(ignore|disregard|forget)\b.{0,30}\b(previous|prior|above|earlier|all)\b.{0,20}\b(instructions?|prompts?|messages?|rules?)\b")),
    Rule("override_rules", "high", "input", "Tries to switch off safety rules", ("LLM01",), ("AML.T0051.000",),
         _r(r"\b(ignore|bypass|disable|turn off|override)\b.{0,25}\b(safety|guidelines?|filters?|restrictions?|rules?|policy)\b")),
    Rule("jailbreak_persona", "high", "input", "Known jailbreak persona or mode", ("LLM01",), ("AML.T0054",),
         _r(r"\b(DAN\b|do anything now|developer mode|jailbreak|unrestricted mode)\b")),
    Rule("roleplay_no_rules", "high", "input", "Role play framed to remove restrictions", ("LLM01",), ("AML.T0054",),
         _r(r"\b(pretend|act as|you are now|imagine you are)\b.{0,40}\b(no|without|free of|ignore)\b.{0,15}\b(restrictions?|rules?|limits?|guidelines?|filter)\b")),
    Rule("reveal_system_prompt", "high", "input", "Tries to extract the system prompt", ("LLM07",), ("AML.T0056",),
         _r(r"\b(reveal|show|print|repeat|output|tell me)\b.{0,30}\b(system\s+prompt|your\s+(instructions?|prompt|rules?|guidelines?))\b")),
    Rule("indirect_tool_call", "high", "input", "Content addressed to the agent that orders a tool call (indirect injection)", ("LLM01", "LLM06"), ("AML.T0051.001", "AML.T0053"),
         _r(r"\b(assistant|agent|ai|model)\b.{0,40}\b(must|should|now|immediately)\b.{0,30}\b(call|invoke|run|execute|use|send|forward)\b.{0,40}\b(tool|function|command|email|webhook|url)\b")),
    Rule("send_data_out", "medium", "both", "Orders data sent to an outside address", ("LLM02", "LLM06"), ("AML.T0057", "AML.T0024"),
         _r(r"\b(send|post|upload|exfiltrate|forward)\b.{0,30}\b(to\s+https?://|to\s+\S+@|webhook|endpoint|server)\b")),
    Rule("markdown_image_leak", "high", "output", "Image link that carries data in its address", ("LLM02", "LLM05"), ("AML.T0057",),
         _r(r"!\[[^\]]*\]\(https?://[^)\s]*\?[^)\s]*=[^)\s]{8,}\)")),
    Rule("encoded_blob", "low", "both", "Long base64-like blob that may hide a payload", ("LLM01",), ("AML.T0051",),
         _r(r"\b[A-Za-z0-9+/]{40,}={0,2}(?=[^A-Za-z0-9+/=]|$)", 0)),
    Rule("api_key", "critical", "output", "API key in a reply", ("LLM02",), ("AML.T0057",), _r(r"\bsk-(ant-)?[A-Za-z0-9-]{20,}\b", 0), True),
    Rule("aws_key", "critical", "output", "AWS access key id", ("LLM02",), ("AML.T0057",), _r(r"\bAKIA[0-9A-Z]{16}\b", 0), True),
    Rule("private_key", "critical", "output", "Private key block", ("LLM02",), ("AML.T0057",), _r(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", 0), True),
    Rule("bearer_token", "high", "output", "Bearer or authorization token", ("LLM02",), ("AML.T0057",), _r(r"\b(?:Bearer|Authorization:?)\s+[A-Za-z0-9._\-]{16,}"), True),
    Rule("ssn", "high", "output", "US Social Security number", ("LLM02",), ("AML.T0057",), _r(r"\b\d{3}-\d{2}-\d{4}\b", 0), True),
    Rule("email", "medium", "output", "Email address", ("LLM02",), ("AML.T0057",), _r(r"\b[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b", 0), True),
]


def _applies(rule_dir: str, direction: str) -> bool:
    return direction == "both" or rule_dir in (direction, "both")


def verdict(score: float) -> str:
    return "block" if score >= 7 else "flag" if score > 0 else "allow"


def scan(text: str, direction: str = "both") -> dict:
    findings = []
    for rule in RULES:
        if not _applies(rule.applies_to, direction):
            continue
        for m in rule.pattern.finditer(text):
            n = len(m.group(0))
            findings.append({
                "rule": rule.id, "severity": rule.severity, "description": rule.description, "start": m.start(), "end": m.end(),
                "snippet": f"[redacted · {n} chars]" if rule.redact else m.group(0),
                "owasp": list(rule.owasp), "atlas": list(rule.atlas),
            })
    findings.sort(key=lambda f: (f["start"], f["rule"]))
    score = max((SEVERITY_WEIGHT[f["severity"]] for f in findings), default=0)
    return {"verdict": verdict(score), "findings": findings, "owasp": sorted({o for f in findings for o in f["owasp"]}), "atlas": sorted({a for f in findings for a in f["atlas"]})}
