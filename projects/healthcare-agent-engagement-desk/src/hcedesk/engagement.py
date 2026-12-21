from __future__ import annotations

PHASES = [
    (
        "discovery",
        "Pre-sales demo",
        "Demonstrate the one workflow on the client's own queue",
        "Scope note: the workflow, the four systems and the named approver per write",
        "Press Investigate on a queued refill in section 2.",
    ),
    (
        "requirements",
        "Requirements",
        "Map each system, its interface, its owner and what the agent may change",
        "Integration inventory confirmed with the client",
        "Press Confirm inventory in section 3.",
    ),
    (
        "design",
        "Solution design",
        "Decide write path, PHI boundary, model role, fallback and audit; draw the data flow",
        "Design review passed and architecture diagram agreed",
        "Record the five design decisions in section 4.",
    ),
    (
        "integration",
        "Integration",
        "Connect EHR, claims, pharmacy and CRM behind one tool layer with contract checks",
        "Four passing system contract checks",
        "Press Run contract checks in section 5.",
    ),
    (
        "golive",
        "Implementation and go-live",
        "Run the go-live checklist with the client's security, compliance and operations leads",
        "Signed go-live checklist",
        "Tick the four blocking controls in section 6.",
    ),
    (
        "postlaunch",
        "Post-launch support",
        "Review overrides weekly; turn repeated causes into reusable platform components",
        "Weekly executive readout and a client session brief prepared",
        "Prepare a client session brief in section 8.",
    ),
]

CHECKS = [
    ("phi", "PHI is masked in every trace, log and model prompt", "security"),
    ("minimum", "Each tool returns only the fields the workflow needs", "security"),
    ("writes", "Every write names an approver role and is logged", "compliance"),
    ("audit", "The audit log is tamper-evident and exportable", "compliance"),
    ("fallback", "When a system is down the agent says so and hands the case to a person", "operations"),
    ("runbook", "Operations staff have a runbook and an override path", "operations"),
    ("baseline", "A baseline for hours per case was measured before launch", "executive sponsor"),
]
BLOCKING = {"phi", "minimum", "writes", "audit"}


def readiness(done: list[str]) -> dict:
    ids = {c[0] for c in CHECKS}
    done_set = set(done) & ids
    missing_blocking = sorted(BLOCKING - done_set)
    missing = [c[1] for c in CHECKS if c[0] not in done_set]
    verdict = "NOT READY" if missing_blocking else ("READY WITH OPEN ITEMS" if missing else "READY")
    return {
        "verdict": verdict,
        "blocking_open": missing_blocking,
        "open": missing,
        "done": len(done_set),
        "total": len(CHECKS),
    }


def progress(states: dict) -> dict:
    investigated = int(states.get("investigated", 0))
    approved = int(states.get("approved", 0))
    inventory_confirmed = bool(states.get("inventory_confirmed"))
    design = states.get("design") or {"verdict": "IN REVIEW", "chosen_count": 0, "decision_count": 5}
    integration = states.get("integration")
    golive = states.get("golive") or readiness([])
    briefs = int(states.get("briefs_generated", 0))
    total_cases = int(states.get("cases_total", 6))

    design_ready = design.get("verdict") == "DESIGN READY"
    integration_ok = bool(integration and integration.get("all_passed"))
    golive_ok = golive.get("verdict") in ("READY WITH OPEN ITEMS", "READY")
    postlaunch_ok = golive_ok and briefs >= 1

    evidence = {
        "discovery": (
            f"{investigated} of {total_cases} sample refills worked; {approved} write(s) approved by a named person"
            if investigated
            else "No cases worked yet"
        ),
        "requirements": "4 of 4 systems mapped and confirmed" if inventory_confirmed else "0 of 4 systems confirmed",
        "design": (
            f"{design.get('chosen_count', 0)} of {design.get('decision_count', 5)} "
            f"decisions recorded; review {design.get('verdict')}"
        ),
        "integration": (
            f"{integration.get('passed', 0)} of {integration.get('total', 4)} contract checks passed"
            if integration
            else "Contract checks not run"
        ),
        "golive": (
            "Checklist not started"
            if golive.get("done", 0) == 0
            else f"checklist {golive.get('verdict')} ({golive.get('done', 0)} of {golive.get('total', 7)} confirmed)"
        ),
        "postlaunch": (
            f"{briefs} client brief(s) prepared; readout and backlog ready"
            if postlaunch_ok
            else "Readout ready after go-live; session brief not prepared"
        ),
    }
    done_map = {
        "discovery": investigated >= 1,
        "requirements": inventory_confirmed,
        "design": design_ready,
        "integration": integration_ok,
        "golive": golive_ok,
        "postlaunch": postlaunch_ok,
    }
    phases = []
    current = None
    next_gate = None
    for pid, name, work, deliverable, hint in PHASES:
        done = done_map[pid]
        status = "done" if done else ("current" if current is None else "todo")
        if not done and current is None:
            current = pid
            next_gate = {"id": pid, "name": name, "deliverable": deliverable, "hint": hint}
        phases.append(
            {
                "id": pid,
                "name": name,
                "work": work,
                "deliverable": deliverable,
                "hint": hint,
                "status": status,
                "evidence": evidence[pid],
            }
        )
    return {
        "phases": phases,
        "current": current,
        "next_gate": next_gate,
        "completed": sum(1 for p in phases if p["status"] == "done"),
        "total": len(PHASES),
    }


COMPONENTS = {
    "authorization expired": "Authorization-expiry watcher that opens a renewal 14 days before the end date",
    "diagnosis missing on order": "Order completeness check at signing, before the claim is built",
    "address mismatch": "Address reconciliation between CRM and pharmacy on every fill",
    "eligibility lapsed": "Eligibility re-check before each refill cycle",
    "order unsigned": "Signature reminder routed to the prescriber's inbox",
}

MINUTES = {
    "authorization expired": 40,
    "diagnosis missing on order": 25,
    "address mismatch": 20,
    "eligibility lapsed": 35,
    "order unsigned": 15,
}
