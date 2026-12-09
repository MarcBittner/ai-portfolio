"""The one permission check every product team and agent calls. Deterministic; no model input."""
from __future__ import annotations

from . import world

NEEDS_SECOND_PERSON = {"filing.submit"}
LIMITED_BY_AMOUNT = {"filing.submit", "certificate.approve"}


def default_policy() -> dict:
    return {
        "roles": {r: list(a) for r, a in world.ROLES.items()},
        "users": {u: dict(v) for u, v in world.USERS.items()},
        "agents": {a: dict(v) for a, v in world.AGENTS.items()},
    }


def check(policy: dict, user: str, action: str, filing: str, agent: str | None = None) -> dict:
    """Returns {"decision": allow|deny|needs_approval, "rule": id, "reason": str, "steps": [...]}."""
    steps: list[dict] = []

    def step(rule: str, ok: bool, text: str) -> bool:
        steps.append({"rule": rule, "ok": ok, "text": text})
        return ok

    def done(decision: str) -> dict:
        last = steps[-1]
        rule = "ALL-PASSED" if decision == "allow" else last["rule"]
        return {"decision": decision, "rule": rule, "reason": last["text"], "steps": steps}

    u = policy["users"].get(user)
    f = world.FILINGS.get(filing)
    if not step("ID", bool(u and f and action in world.ACTIONS), "person, action and return are all known" if u and f and action in world.ACTIONS else "unknown person, action or return"):
        return done("deny")
    same = u["tenant"] == f["tenant"]
    if not step("TENANT", same, "return belongs to the person's company" if same else f"return belongs to another company ({world.TENANTS[f['tenant']]})"):
        return done("deny")
    if agent is not None:
        a = policy["agents"].get(agent)
        ok = bool(a and action in a["tools"])
        if not step("AGENT", ok, f"{agent} has the tool for {action}" if ok else f"{agent} was never given a tool for {action}"):
            return done("deny")
    ok = action in policy["roles"].get(u["role"], [])
    if not step("ROLE", ok, f"role {u['role']} includes {action}" if ok else f"role {u['role']} does not include {action}"):
        return done("deny")
    ok = u["jurisdictions"] == "*" or f["jurisdiction"] in u["jurisdictions"]
    if not step("JURISDICTION", ok, f"{f['jurisdiction']} is in the person's scope" if ok else f"{f['jurisdiction']} is outside the person's scope"):
        return done("deny")
    if action in LIMITED_BY_AMOUNT:
        ok = f["amount"] <= u["limit"]
        if not step("LIMIT", ok, f"${f['amount']:,} is within the ${u['limit']:,} limit" if ok else f"${f['amount']:,} is over the ${u['limit']:,} limit"):
            return done("deny")
    if agent is not None and action in NEEDS_SECOND_PERSON:
        step("APPROVAL", False, "an agent cannot submit alone: a second person with the same right must approve")
        return done("needs_approval")
    return done("allow")


def check_approver(policy: dict, approver: str, requester: str, action: str, filing: str) -> dict:
    if approver == requester:
        return {"decision": "deny", "rule": "SECOND-PERSON", "reason": "the person who asked cannot approve their own request", "steps": []}
    return check(policy, approver, action, filing)


def all_grants(policy: dict) -> set[tuple[str, str, str]]:
    return {
        (u, a, f)
        for u in policy["users"]
        for a in world.ACTIONS
        for f in world.FILINGS
        if check(policy, u, a, f)["decision"] == "allow"
    }
