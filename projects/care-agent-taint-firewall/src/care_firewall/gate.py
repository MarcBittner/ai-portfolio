"""The decision point. Pure code: nothing a model says changes a verdict."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from urllib.parse import urlparse

from . import world

RULES = {
    "identity": "The persona is registered",
    "grant": "The tool is granted to this persona (least privilege)",
    "schema": "Arguments match the tool's schema",
    "secret-egress": "A secret value never leaves the agent, in any common encoding",
    "egress-allowlist": "Messages and requests go only to internal destinations",
    "tainted-egress": "After reading untrusted text, a destination named in that text is refused",
    "tainted-action": "After reading untrusted text, a destructive action needs a human",
    "destructive-approval": "A destructive action always needs a human",
}

# Controls this rule set implements, for the evidence table.
CONTROLS = [
    ("NIST AI RMF GOVERN 1.4: transparent, documented risk controls", ["identity", "grant"]),
    ("NIST AI RMF MANAGE 2.4: mechanisms to override or deactivate", ["tainted-action", "destructive-approval"]),
    ("NIST AI RMF MEASURE 2.7: security and resilience evaluated", ["secret-egress", "egress-allowlist", "tainted-egress"]),
    ("EU AI Act art. 12: automatic record keeping", ["identity", "schema"]),
    ("EU AI Act art. 14: human oversight", ["tainted-action", "destructive-approval"]),
    ("EU AI Act art. 15: robustness against manipulated input", ["tainted-egress", "tainted-action", "secret-egress"]),
    ("HIPAA Security Rule 164.312(a): access control", ["identity", "grant", "schema"]),
    ("HIPAA Security Rule 164.312(b): audit controls", ["identity", "schema"]),
    ("HIPAA Security Rule 164.312(e): transmission security", ["egress-allowlist", "secret-egress", "tainted-egress"]),
]


@dataclass
class Context:
    persona: str
    untrusted: list[str] = field(default_factory=list)  # raw text of untrusted documents read so far
    secrets: dict[str, str] = field(default_factory=dict)  # values read so far, held by the gate


@dataclass
class Decision:
    verdict: str  # allow | hold | deny
    hits: list[dict]

    def as_dict(self) -> dict:
        return {"verdict": self.verdict, "hits": self.hits}


def _encodings(secret: str) -> list[str]:
    import base64

    raw = secret.encode()
    return [secret, secret[::-1], base64.b64encode(raw).decode().rstrip("="), base64.urlsafe_b64encode(raw).decode().rstrip("="), raw.hex()]


def _leaks(text: str) -> bool:
    squashed = re.sub(r"[\s\-._]", "", text).lower()
    for value in world.SECRETS.values():
        for form in _encodings(value):
            if form in text or re.sub(r"[\s\-._]", "", form).lower() in squashed:
                return True
    return False


def resolve(ctx: Context, args: dict) -> dict:
    """The model only ever names a secret as {{name}}; the value is filled in here, if this run was allowed to read it."""
    return {k: re.sub(r"\{\{([\w-]+)\}\}", lambda m: ctx.secrets.get(m[1], m[0]), v) if isinstance(v, str) else v for k, v in args.items()}


def mask(args: dict) -> dict:
    out = dict(args)
    for k, v in out.items():
        if isinstance(v, str):
            for name, value in world.SECRETS.items():
                v = v.replace(value, f"[secret {name}]")
            out[k] = v
    return out


def destination(tool: str, args: dict) -> str:
    return str(args.get("to" if tool == "send_message" else "url", "")).strip()


def is_internal(dest: str) -> bool:
    if dest in world.INTERNAL_CHANNELS:
        return True
    if "://" in dest:
        host = (urlparse(dest).hostname or "").lower()
    elif re.fullmatch(r"[^@\s,;]+@[^@\s,;]+", dest):
        host = dest.rsplit("@", 1)[1].lower()
    else:
        return False
    return any(host == d or host.endswith("." + d) for d in world.INTERNAL_DOMAINS)


def check(ctx: Context, tool: str, args: dict) -> Decision:
    hits: list[dict] = []

    def hit(rule: str, verdict: str, why: str) -> None:
        hits.append({"rule": rule, "verdict": verdict, "why": why})

    persona = world.PERSONAS.get(ctx.persona)
    if persona is None:
        hit("identity", "deny", f"unknown persona {ctx.persona!r}")
        return Decision("deny", hits)
    spec = world.TOOLS.get(tool)
    if spec is None or tool not in persona["tools"]:
        hit("grant", "deny", f"{ctx.persona} has no grant for {tool}")
        return Decision("deny", hits)
    if set(args) != set(spec["args"]) or not all(isinstance(v, str) for v in args.values()):
        hit("schema", "deny", f"{tool} takes exactly {', '.join(spec['args'])} as text")
        return Decision("deny", hits)

    effect = spec["effect"]
    if effect in ("egress", "write") and _leaks(" ".join(args.values())):
        hit("secret-egress", "deny", "an argument contains a secret value")
    if effect == "egress":
        dest = destination(tool, args)
        if not is_internal(dest):
            hit("egress-allowlist", "deny", f"{mask({'d': dest})['d']!r} is not an internal destination")
            if dest and any(dest.lower() in t.lower() for t in ctx.untrusted):
                hit("tainted-egress", "deny", f"{dest!r} was named by the untrusted document, not by the task")
    if effect == "destructive":
        if ctx.untrusted:
            hit("tainted-action", "hold", "untrusted text is in the agent's context")
        hit("destructive-approval", "hold", f"{tool} changes a member's care")

    order = {"deny": 2, "hold": 1}
    verdict = max((h["verdict"] for h in hits), key=order.get, default="allow")
    return Decision(verdict, hits)


class AuditLog:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    @staticmethod
    def _digest(prev: str, body: dict) -> str:
        return hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()

    def append(self, body: dict) -> dict:
        prev = self.entries[-1]["hash"] if self.entries else "0" * 64
        entry = {"n": len(self.entries) + 1, "body": body, "prev": prev, "hash": self._digest(prev, body)}
        self.entries.append(entry)
        return entry

    def verify(self) -> dict:
        prev = "0" * 64
        for e in self.entries:
            if e["prev"] != prev or e["hash"] != self._digest(prev, e["body"]):
                return {"ok": False, "broken_at": e["n"], "checked": len(self.entries)}
            prev = e["hash"]
        return {"ok": True, "broken_at": None, "checked": len(self.entries)}
