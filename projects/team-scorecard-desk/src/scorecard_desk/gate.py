"""Deterministic review checks and the merge gate. A model may add findings, never remove them."""

import re

from scorecard_desk import catalog

HIGH = "high"
PATTERNS = [
    ("secret", re.compile(r"(sk_live_|AKIA[0-9A-Z]{8}|(api_key|secret|password|token)\s*=\s*[\"'])", re.I),
     "a credential is written into the source"),
    ("sql-injection", re.compile(r"f[\"'].*\b(SELECT|UPDATE|DELETE|INSERT)\b.*\{", re.I),
     "SQL is built by string formatting"),
    ("missing-timeout", re.compile(r"requests\.(get|post|put|delete)\((?!.*timeout)"),
     "outbound call without a timeout"),
]


def added(diff: list[str]) -> dict[int, str]:
    return {i: line[1:] for i, line in enumerate(diff, 1) if line.startswith("+")}


def rule_findings(diff: list[str]) -> list[dict]:
    new = added(diff)
    out = [
        {"line": n, "rule": rid, "severity": HIGH, "why": why, "by": "rule"}
        for n, text in new.items()
        for rid, rx, why in PATTERNS
        if rx.search(text)
    ]
    for n, text in new.items():
        if text.strip().startswith("except") and new.get(n + 1, "").strip() == "pass":
            out.append({"line": n, "rule": "swallowed-error", "severity": HIGH,
                        "why": "an exception is silently discarded", "by": "rule"})
    if not any("def test_" in t for t in new.values()):
        out.append({"line": min(new, default=1), "rule": "no-tests", "severity": HIGH,
                    "why": "the change adds no test", "by": "rule"})
    return out


def verdict(findings: list[dict], service_id: str) -> dict:
    card = next(c for c in catalog.scorecards() if c["id"] == service_id)
    if any(f["severity"] == HIGH for f in findings):
        return {"gate": "SEND_BACK", "reason": "a high-severity finding is open", "level": card["level"]}
    if findings:
        return {"gate": "HUMAN_REVIEW", "reason": "the model raised a concern a person has to judge",
                "level": card["level"]}
    if card["level"] == "None":
        return {"gate": "HUMAN_REVIEW",
                "reason": f"{service_id} fails Bronze, so no change merges on checks alone",
                "level": card["level"]}
    return {"gate": "OK_TO_APPROVE", "reason": "no findings and the service meets Bronze",
            "level": card["level"]}
