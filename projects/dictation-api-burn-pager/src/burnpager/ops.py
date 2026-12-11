"""Which fix may run, what it changes, and the runbook the incident leaves behind."""

from __future__ import annotations

from . import llm, slo
from .investigate import CAUSES
from .sim import AFTER, NOW, Scenario

ACTIONS = {
    "rollback": "Roll back the last deploy",
    "stop_query": "Cancel the long database query",
    "renew_certificate": "Install the renewed certificate",
    "drain_host": "Drain the broken host",
    "watch": "Do nothing, keep watching",
}
COMMANDS = {
    "rollback": "kubectl rollout undo deployment/{service}",
    "stop_query": "psql -c \"select pg_cancel_backend(pid) from pg_stat_activity where state='active' and query_start < now() - interval '10 min'\"",
    "renew_certificate": "terraform apply -target=aws_acm_certificate.speech_gateway_us_east && kubectl rollout restart deployment/speech-model-gateway",
    "drain_host": "aws elbv2 deregister-targets --target-group-arn $TG --targets Id=worker-7",
    "watch": "# no change; the alert did not fire",
}
FIRST_CHECK = {
    "bad_deploy": "Compare the error start time with the last deploy.",
    "db_saturation": "Look at pg_stat_activity before touching any deploy.",
    "expired_certificate": "Run openssl s_client against the failing endpoint and read the dates.",
    "bad_host": "Group failed requests by host.",
    "transient": "Check whether the 1-hour window is also hot before waking anyone.",
}


def gate(action: str, cause: str) -> tuple[bool, str]:
    if action not in ACTIONS:
        return False, "Unknown action."
    expected = CAUSES[cause][1]
    if action == expected:
        return True, f"It matches the established cause: {CAUSES[cause][0]}."
    if action == "rollback":
        return False, f"The evidence points to {CAUSES[cause][0]}, so a rollback would add a change and fix nothing."
    return False, f"The evidence points to {CAUSES[cause][0]}; this action does not address it."


def execute(eng, sc: Scenario, action: str, objective: float) -> dict:
    after = slo.evaluate(eng, sc.key, sc.service, NOW + AFTER, objective)
    return {"command": COMMANDS[action].format(service=sc.service), "minutes": AFTER, "burn_5m": after["burn_5m"],
            "burn_1h": after["burn_1h"], "decision": after["decision"]}


def runbook(sc: Scenario, cause: str, action: str | None, visitor: str = "") -> dict:
    facts = "; ".join(t for _, _, t in sc.evidence if not t.startswith("user-agent"))
    note, source = "", "template"
    try:
        ans = llm.chat("Write one or two plain sentences telling a new on-call engineer how to recognise this failure. No numbers.",
                       f"Cause: {CAUSES[cause][0]}. Evidence: {facts}", visitor=visitor, max_tokens=80, timeout=40)
        text = " ".join(ans.text.split())[:400]
        # A small model invents figures; any number not in the evidence discards the draft.
        if text and all(n in facts for n in _numbers(text)):
            note, source = text, f"{ans.label} (tier {ans.tier})"
    except llm.LLMUnavailable:
        pass
    note = note or f"This looks like {CAUSES[cause][0]}."
    fix = CAUSES[cause][1]
    md = "\n".join([
        f"# Runbook: {sc.service}, {CAUSES[cause][0]}", "", note, "",
        "1. Open the burn-rate alert and confirm both of its windows are still hot.",
        f"2. {FIRST_CHECK.get(cause, 'Escalate to the service owner.')}",
        f"3. Fix: {ACTIONS.get(fix, 'escalate')}", f"   `{COMMANDS.get(fix, '').format(service=sc.service)}`",
        "4. Wait for the short window to fall below the threshold, then close the page.", "",
        f"Last incident: action taken was {ACTIONS.get(action, 'none')}."])
    return {"markdown": md, "intro_source": source}


def _numbers(text: str) -> list[str]:
    return [w.strip(".,;:()x%") for w in text.split() if any(c.isdigit() for c in w)]
