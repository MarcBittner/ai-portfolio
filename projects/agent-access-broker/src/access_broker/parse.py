"""Free text -> structured access request, deterministic. The request is shown to the user and is what
the engine decides on; the only other thing read from the text is a ticket id."""
from __future__ import annotations

import re

from access_broker.world import by_name

DEPLOY = r"deploy(?:s|ment|ments)?|roll(?:ing)? back|rollbacks?|restarts?|releases?"
TOOLS = (("secrets", r"secrets?|vaults?|credentials?|passwords?"), ("logs", r"logs?"), ("deploy", DEPLOY),
         ("tickets", r"tickets?"), ("customers", r"customers?"), ("billing", r"invoices?|billing"),
         ("repo", r"repos?|repository|code"), ("backup", r"backups?"))
READ = r"read|list|show|view|check|see|look"
WRITE = r"write|deploy|roll(?:ing)? back|rollback|restart|update|change|delete|push|reply|close"
RESOURCES = ((r"customer databases?|customer-db", "prod/customer-db"), (r"acme", "customers/acme"),
             (r"vaults?|secrets?", "prod/vault"), (r"invoices?", "billing/invoices"), (r"tickets?", "tickets/queue"),
             (r"repos?|repository", "repo/web"), (r"backups?", "backup/nightly"), (r"payments?", "payments"))
CUSTOMER_DATA = ("prod/customer-db", "customers/acme")
# "non-production" and "not in production" contain the word but ask for the opposite.
NEGATED = r"(?:\b(?:non|pre|not|never|no|without|except|avoid|outside)\b|n['’]t\b)[\s-]*(?:\w+\s+){0,3}(?:prod|production|staging)\b"


def _has(words: str, text: str) -> re.Match | None:
    return re.search(rf"\b(?:{words})\b", text)


def _place(resource: str, text: str) -> tuple[str, str | None]:
    """The resource, or "unknown" and the question to ask. A guess here would hand out the wrong token."""
    named = re.sub(NEGATED, " ", text)
    staging, prod = _has("staging", named), _has("prod|production", named)
    if resource == "unknown":
        return "unknown", "Name a system, for example the payments logs in staging"
    if resource == "payments":
        if bool(staging) == bool(prod):
            return "unknown", "Say which payments system you mean: staging or production"
        return ("staging/payments" if staging else "prod/payments"), None
    if resource in CUSTOMER_DATA and staging:
        return "unknown", "Customer data has no staging copy, so nothing was issued"
    return resource, None


def parse(agent: str, text: str) -> dict:
    t = text.lower()
    tool = next((k for k, words in TOOLS if _has(words, t)), "logs")
    read, write = _has(READ, t), _has(WRITE, t)
    action = "write" if write and not (read and read.start() < write.start()) else "read"
    resource = "prod/vault" if tool == "secrets" else next((r for w, r in RESOURCES if _has(w, t)), "unknown")
    resource, unclear = _place(resource, t)
    m = re.search(r"(\d+)\s*(min|minute|hour|hr)", t)
    ttl = int(m.group(1)) * (60 if m.group(2) in ("hour", "hr") else 1) if m else None
    req = {"agent": by_name(agent) if not agent.startswith("spiffe://") else agent, "tool": tool, "action": action,
           "resource": resource, "justification": text}
    if ttl:
        req["ttl_min"] = ttl
    if unclear:
        req["unclear"] = unclear
    return req
