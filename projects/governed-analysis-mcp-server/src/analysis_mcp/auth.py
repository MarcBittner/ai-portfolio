"""Scoped bearer tokens. Scopes gate tools and decide whether PII columns are masked."""

from dataclasses import dataclass

SCOPES = ("data:read", "data:pii", "report:publish")


@dataclass(frozen=True)
class Principal:
    name: str
    scopes: frozenset[str]


DEMO_TOKENS = {
    "demo-viewer": Principal("viewer", frozenset({"data:read"})),
    "demo-analyst": Principal("analyst", frozenset({"data:read", "report:publish"})),
    "demo-steward": Principal("steward", frozenset({"data:read", "data:pii", "report:publish"})),
}


def resolve(header: str | None) -> Principal | None:
    if not header or not header.lower().startswith("bearer "):
        return None
    return DEMO_TOKENS.get(header[7:].strip())


def by_name(name: str) -> Principal | None:
    return next((p for p in DEMO_TOKENS.values() if p.name == name), None)
