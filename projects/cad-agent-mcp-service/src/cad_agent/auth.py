"""Scoped bearer tokens. Scopes gate tools; the audit log records who used what."""

import secrets
from dataclasses import dataclass

SCOPES = ("cad:read", "cad:write", "cad:export", "script:run")


@dataclass(frozen=True)
class Principal:
    name: str
    scopes: frozenset[str]
    max_queued: int = 4


TOOL_SCOPE = {
    "list_parts": "cad:read", "get_properties": "cad:read", "check_dfm": "cad:read",
    "render_svg": "cad:read", "create_part": "cad:write", "add_hole": "cad:write",
    "quote": "cad:export", "run_cad_script": "script:run",
}

DEMO_TOKENS = {
    "demo-viewer": Principal("viewer", frozenset({"cad:read"})),
    "demo-designer": Principal("designer", frozenset({"cad:read", "cad:write", "cad:export"})),
    "demo-agent": Principal(
        "design-agent", frozenset({"cad:read", "cad:write", "cad:export", "script:run"})),
}


class TokenStore:
    def __init__(self):
        self.tokens = dict(DEMO_TOKENS)

    def resolve(self, header: str | None) -> Principal | None:
        if not header or not header.lower().startswith("bearer "):
            return None
        return self.tokens.get(header[7:].strip())

    def issue(self, name: str, scopes: list[str]) -> tuple[str, Principal]:
        bad = [s for s in scopes if s not in SCOPES]
        if bad:
            raise ValueError(f"unknown scope: {bad[0]}")
        token = "tok-" + secrets.token_hex(8)
        principal = Principal(name[:30], frozenset(scopes))
        self.tokens[token] = principal
        return token, principal


def allowed(principal: Principal, tool: str) -> bool:
    need = TOOL_SCOPE.get(tool)
    return need is not None and need in principal.scopes
