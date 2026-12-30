def incident_report(ticket: dict, before: dict, after: dict, settings: dict) -> str:
    finding = before["findings"][0]
    changed = [f"- {s['label']}: {s['options'][0]} -> {settings[s['key']]}" for s in ticket["settings"] if settings[s["key"]] != s["options"][0]]
    if not changed:
        verdict = "No change tested yet."
    elif after["failed"] == 0:
        verdict = f"Replay passed: 0 of {after['total']} calls failed."
    else:
        verdict = f"Replay FAILED: {after['failed']} of {after['total']} calls still fail. Do not roll out."
    lines = [
        f"INCIDENT: {ticket['title']}",
        f"Impact: {before['failed']} of {before['total']} test calls failed.",
        f"Root cause ({finding['layer']}): {finding['cause']}.",
        "Evidence:",
        *[f"- {e}" for e in finding["evidence"]],
        "",
        "CHANGE RECORD",
        f"Owner: {finding['owner']}",
        f"Recommended: {finding['action']}",
        "Tested:",
        *(changed or ["- nothing"]),
        f"Result: {verdict}",
        f"Rollback: {finding['rollback']}",
        "",
        f"ESCALATION PATH: {finding['escalate']}",
        f"Example call IDs: {', '.join(finding['examples'])}",
        f"FAILOVER: {ticket['failover']}",
    ]
    return "\n".join(lines)
