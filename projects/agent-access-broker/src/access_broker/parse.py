"""Free text -> structured access request, deterministic. The result is shown to the user and is
what the engine sees; the text itself never is."""
from __future__ import annotations

import re

from access_broker.world import by_name

TOOLS = (("secrets", ("secret", "vault", "credential", "password")), ("logs", ("log",)),
         ("deploy", ("deploy", "roll back", "rollback", "restart", "release")), ("tickets", ("ticket",)),
         ("customers", ("customer",)), ("billing", ("invoice", "billing")), ("repo", ("repo", "code")),
         ("backup", ("backup",)))
WRITE = ("write", "deploy", "roll back", "rollback", "restart", "update", "change", "delete", "push", "reply", "close")
RESOURCES = (("customer database", "prod/customer-db"), ("customer-db", "prod/customer-db"), ("acme", "customers/acme"),
             ("vault", "prod/vault"), ("secret", "prod/vault"), ("invoice", "billing/invoices"),
             ("ticket", "tickets/queue"), ("repo", "repo/web"), ("backup", "backup/nightly"), ("payments", "payments"))


def parse(agent: str, text: str) -> dict:
    t = text.lower()
    tool = next((k for k, words in TOOLS if any(w in t for w in words)), "logs")
    action = "write" if any(w in t for w in WRITE) else "read"
    resource = next((r for w, r in RESOURCES if w in t), "unknown")
    if resource == "payments":
        resource = "staging/payments" if "staging" in t and "prod" not in t else "prod/payments"
    if tool == "secrets":
        resource = "prod/vault"
    m = re.search(r"(\d+)\s*(min|minute|hour|hr)", t)
    ttl = int(m.group(1)) * (60 if m.group(2) in ("hour", "hr") else 1) if m else None
    req = {"agent": by_name(agent) if not agent.startswith("spiffe://") else agent, "tool": tool, "action": action,
           "resource": resource, "justification": text}
    if ttl:
        req["ttl_min"] = ttl
    return req
