"""Effective permissions from IAM policy documents: an explicit Deny beats any Allow."""

from __future__ import annotations

import json
from dataclasses import dataclass
from fnmatch import fnmatchcase


@dataclass(frozen=True)
class Statement:
    effect: str
    actions: tuple[str, ...]
    resources: tuple[str, ...]
    conditional: bool
    source: str


def _list(v) -> list[str]:
    return [v] if isinstance(v, str) else list(v or [])


def statements(document, source: str) -> list[Statement]:
    """Raises ValueError on anything it cannot read, so the caller reports it instead of treating it as empty."""
    doc = json.loads(document) if isinstance(document, str) else document
    if not isinstance(doc, dict) or "Statement" not in doc:
        raise ValueError("not a policy document")
    raw = doc["Statement"]
    out = []
    for s in [raw] if isinstance(raw, dict) else raw:
        if not isinstance(s, dict) or s.get("Effect") not in ("Allow", "Deny"):
            raise ValueError("statement without an Effect")
        if "NotAction" in s or "NotResource" in s:
            raise ValueError("NotAction / NotResource is not evaluated")
        out.append(Statement(s["Effect"], tuple(_list(s.get("Action"))), tuple(_list(s.get("Resource"))), "Condition" in s, source))
    return out


def matches(st: Statement, action: str, arn: str) -> bool:
    return (any(fnmatchcase(action.lower(), a.lower()) for a in st.actions)
            and any(fnmatchcase(arn, r) for r in st.resources))


def allowed(sts: list[Statement], action: str, arn: str) -> Statement | None:
    """The Allow that grants it, or None. A conditional Deny is not trusted to block."""
    if any(s.effect == "Deny" and not s.conditional and matches(s, action, arn) for s in sts):
        return None
    return next((s for s in sts if s.effect == "Allow" and matches(s, action, arn)), None)
