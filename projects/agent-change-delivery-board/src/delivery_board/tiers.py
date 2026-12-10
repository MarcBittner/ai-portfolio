"""Review tier is decided by code. A model may raise it, never lower it."""

import re

TIERS = {
    1: ("T1", "Checks only", "automated checks pass; no person has to read it"),
    2: ("T2", "One engineer", "one engineer reads the diff and the tests"),
    3: ("T3", "Owner and security", "the code owner and a security reviewer both sign"),
}

SIGNALS = {
    "money": (3, "moves money or changes a fee", r"\b(fees?|billing|payments?|invoices?|payouts?|transfers?|rebalanc\w*|trades?|ledger)\b"),
    "access": (3, "changes who can see or do something", r"\b(auth\w*|permissions?|roles?|login|sso|tokens?|access)\b"),
    "client_data": (3, "touches client personal or account data", r"\b(client (data|records?)|pii|ssn|account numbers?|date of birth|export\w*)\b"),
    "schema": (3, "migrates the database", r"\b(migrations?|schema|backfill|drop (a )?column|alter table)\b"),
    "agent": (3, "changes what a customer-facing agent may do", r"\b(agent (tools?|prompts?|actions?)|guardrails?|model prompts?)\b"),
    "integration": (2, "changes a third-party integration", r"\b(integrations?|sync\w*|webhooks?|connectors?|custodians?|crm|third[- ]party|grpc|protobuf)\b"),
}


def detect(text: str) -> list[str]:
    low = text.lower()
    return [k for k, (_, _, rx) in SIGNALS.items() if re.search(rx, low)]


def required(touches: list[str], lines: int = 0, has_tests: bool = True) -> tuple[int, list[str]]:
    tier, why = 1, []
    for t in touches:
        level, text, _ = SIGNALS[t]
        tier = max(tier, level)
        why.append(f"{text} (T{level})")
    if lines > 300:
        tier = max(tier, 2)
        why.append("more than 300 changed lines (T2)")
    if not has_tests:
        tier = max(tier, 2)
        why.append("no tests came with it (T2)")
    return tier, why or ["small, tested, touches nothing sensitive (T1)"]
