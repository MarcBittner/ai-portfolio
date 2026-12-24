"""Free text -> structured access request, deterministic. The request is shown to the user and is what
the engine decides on; the only other thing read from the text is a ticket id."""
from __future__ import annotations

import re

from access_broker.world import by_name

DEPLOY = r"deploy(?:s|ment|ments)?|roll(?:ing)? back|rollbacks?|restarts?|releases?"
TOOLS = (("secrets", r"secrets?|vaults?|credentials?|passwords?"), ("logs", r"logs?"), ("deploy", DEPLOY),
         ("tickets", r"tickets?"), ("customers", r"customers?|acme"), ("billing", r"invoices?|billing"),
         ("repo", r"repos?|repository|code"), ("backup", r"backups?"))
READ = r"read|list|show|view|check|see|look|inspect|summari[sz]e|search"
# These say that access is wanted, not what for, so a verb that changes something wins over them.
WANT = r"need|get|open|access"
WRITE = (r"(?:write|deploy|roll(?:ing)? back|rollback|restart|update|change|delete|push|reply|close|drop|wipe|purge|remove|"
         r"erase|truncate|edit|modify)(?!\s+(?:status|history|logs?|notes|plan))")
# "do not delete anything" is no request to delete, and "do not read it" is no request to read.
NOT_ASKED = rf"(?:\b(?:not|never|without)\b|n['’]t\b)\s+(?:{READ}|{WANT}|{WRITE})\b"
UNITS = {"s": 1 / 60, "m": 1, "h": 60, "d": 1440, "w": 10080}
UNIT = r"(?:seconds?|secs?|s|minutes?|mins?|m|hours?|hrs?|h|days?|weeks?)\b"
NUMBERS = {"half an": "0.5", "a couple of": "2", "one": "1", "two": "2", "three": "3", "five": "5", "ten": "10", "fifteen": "15", "twenty": "20",
           "thirty": "30", "forty-five": "45", "sixty": "60", "last": "1", "past": "1", "an": "1", "a": "1"}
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


def _minutes(text: str) -> tuple[int | None, str | None]:
    """The shortest time named, rounded down: a wrong guess may only make the token shorter."""
    words = "|".join(NUMBERS)
    text = re.sub(rf"\b({words})\s+(?={UNIT})", lambda m: NUMBERS[m[1]] + " ", text.replace(",", ""))
    found = [float(n) * UNITS[u[0]] for n, u in re.findall(rf"(?<![\w.-])(\d+(?:\.\d+)?)[\s-]*({UNIT})", text)]
    if (found and min(found) <= 0) or (not found and re.search(r"\b(?:seconds|minutes|hours)\b", text)):
        return None, "Give the time as a number of minutes, for example 20 minutes, or leave it out"
    return (max(1, int(min(min(found), 1e6))) if found else None), None


def parse(agent: str, text: str) -> dict:
    t = text.lower()
    asked = re.sub(NOT_ASKED, " ", t)
    tool = next((k for k, words in TOOLS if _has(words, t)), None)
    read, write = _has(READ, asked), _has(WRITE, asked)
    action = "write" if write and not (read and read.start() < write.start()) else "read"
    resource = "prod/vault" if tool == "secrets" else next((r for w, r in RESOURCES if _has(w, t)), "unknown")
    resource, unclear = _place(resource, t)
    if not unclear and not tool:
        unclear = "Say what you want to reach there: logs or deploys"
    if not unclear and not (read or write or _has(WANT, asked)):
        unclear = "Say whether you want to read or change it"
    ttl, no_time = _minutes(t)
    unclear = unclear or no_time
    req = {"agent": by_name(agent) if not agent.startswith("spiffe://") else agent, "tool": tool or "unknown", "action": action,
           "resource": resource, "justification": text}
    if ttl:
        req["ttl_min"] = ttl
    if unclear:
        req["unclear"] = unclear
    return req
