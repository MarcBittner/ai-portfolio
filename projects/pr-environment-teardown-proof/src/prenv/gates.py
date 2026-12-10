"""Pluggable block-on-fail gates. Add one by writing a function that returns None (pass) or (reason, fix)."""

from __future__ import annotations

from collections.abc import Callable

from .spec import ALLOWED_EGRESS, REGIONS, Spec, estimate

Gate = Callable[[Spec], tuple[str, str] | None]
GATES: list[tuple[str, str, str, Gate]] = []


def gate(gid: str, kind: str, title: str) -> Callable[[Gate], Gate]:
    def register(fn: Gate) -> Gate:
        GATES.append((gid, kind, title, fn))
        return fn

    return register


@gate("ID-1", "security", "Workload identity, no stored keys")
def identity(s: Spec):
    if s.identity != "federated":
        return "The environment would get a long-lived access key.", "use federated workload identity"


@gate("ID-2", "security", "No standing admin access")
def admin(s: Spec):
    if s.admin_access != "just-in-time":
        return "Someone would hold permanent admin on a client environment.", "request admin just in time, with an audit record"


@gate("NET-1", "security", "Egress is default-deny")
def egress(s: Spec):
    bad = [h for h in s.egress if h not in ALLOWED_EGRESS]
    if bad:
        return f"Outbound traffic to {', '.join(bad)} is not on the allow list.", "remove it from egress"


@gate("NET-2", "security", "External edge sits behind a firewall")
def edge(s: Spec):
    if s.edge == "external-open":
        return "A public endpoint would have no web application firewall.", "use the external edge with WAF"


@gate("SC-1", "supply chain", "Images are signed")
def signed(s: Spec):
    if not s.image_signed:
        return "The image has no signature, so admission control would reject it.", "sign it in the build pipeline"


@gate("SC-2", "supply chain", "Bill of materials covers code and AI components")
def bom(s: Spec):
    if s.sbom != "code+ai":
        return "The bill of materials does not list the models and prompts in the build.", "generate it with AI components included"


@gate("AI-1", "AI governance", "Coding agents get credentials that expire within an hour")
def agent_credentials(s: Spec):
    if s.author == "coding-agent" and s.credential_hours > 1:
        return f"A coding agent asked for credentials that last {s.credential_hours} hours.", "limit them to 1 hour"


@gate("AI-2", "AI governance", "AI spend has a cap")
def ai_cap(s: Spec):
    if s.ai_budget == 0:
        return "No cap on model spend for this engagement.", "set an AI budget"


@gate("DATA-1", "compliance", "Data stays where the client requires it")
def residency(s: Spec):
    if s.region != REGIONS[s.residency]:
        return f"The client requires {s.residency.upper()} residency but the file says {s.region}.", f"use {REGIONS[s.residency]}"


@gate("COST-1", "cost", "Estimate fits the engagement budget")
def budget(s: Spec):
    total = estimate(s)["total"]
    if total > s.monthly_budget:
        return f"Estimated ${total} a month against a budget of ${s.monthly_budget}.", "raise the budget or shrink the environment"


def run(spec: Spec) -> list[dict]:
    out = []
    for gid, kind, title, fn in GATES:
        found = fn(spec)
        out.append({"id": gid, "kind": kind, "title": title, "passed": found is None,
                    "reason": found[0] if found else "", "fix": found[1] if found else ""})
    return out
