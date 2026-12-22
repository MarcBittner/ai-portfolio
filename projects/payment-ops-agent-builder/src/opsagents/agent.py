"""Run one case: call the playbook's tools, apply the first rule that matches, then apply the guardrails."""

from __future__ import annotations

from .connectors import TOOLS, Systems
from .playbook import OUTCOMES, Condition, Playbook


def holds(condition: Condition, facts: dict) -> bool:
    if condition.fact not in facts:
        return False
    actual = facts[condition.fact]
    if isinstance(actual, str):
        return condition.op == "is" and actual == condition.value.strip().lower()
    try:
        wanted = float(condition.value)
    except ValueError:
        return False
    if condition.op == "is":
        return abs(actual - wanted) < 0.005
    return actual >= wanted if condition.op == "at least" else actual < wanted


def describe(condition: Condition) -> str:
    return f"{condition.fact.replace('_', ' ')} {condition.op} {condition.value}"


def run_case(playbook: Playbook, case: dict, systems: Systems) -> dict:
    facts: dict = {}
    steps: list[dict] = []
    failed: list[str] = []
    for name in playbook.lookups:
        try:
            found, evidence = systems.read(name, case["id"])
        except LookupError as exc:
            failed.append(name)
            steps.append({"tool": name, "system": TOOLS[name].system, "ok": False, "evidence": str(exc)})
            continue
        facts.update(found)
        steps.append({"tool": name, "system": TOOLS[name].system, "ok": True, "evidence": evidence, "facts": found})

    outcome, why = "escalate", "No rule matched, so a person decides."
    if failed:
        why = f"{', '.join(failed)} failed, so a person decides."
    else:
        for number, rule in enumerate(playbook.rules, 1):
            if all(holds(c, facts) for c in rule.when):
                outcome = rule.then
                why = f"Rule {number}: " + " and ".join(describe(c) for c in rule.when)
                break

    label, system, operation, money, always = OUTCOMES[outcome]
    amount = case["amount"] if money else None
    if money and outcome == "post_fee":
        amount = facts.get("processor_fee", case["amount"])
    approval = None
    if always:
        approval = "This decision is always signed by a person."
    elif money and amount > playbook.approval_limit:
        approval = f"${amount:,.2f} is over the team limit of ${playbook.approval_limit:,.2f}."
    return {
        "case_id": case["id"], "title": case["title"], "amount": case["amount"], "steps": steps, "facts": facts,
        "outcome": outcome, "outcome_label": label, "why": why, "system": system, "operation": operation,
        "write_amount": amount, "needs_approval": approval,
    }
