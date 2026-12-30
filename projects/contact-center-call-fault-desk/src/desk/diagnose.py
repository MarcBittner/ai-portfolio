"""Reads call records only: it is not told which ticket or which settings produced them."""


def _one_way(c: dict) -> bool:
    return c["answered"] and c["seconds"] > 0 and (c["packets_to_agent"] == 0) != (c["packets_from_agent"] == 0)


def _refresh_drop(c: dict) -> bool:
    return c["ended_by"] == "pbx" and (c["refresh_response"] or 0) >= 400


def _starved(c: dict) -> bool:
    return not c["answered"] and c["wait_seconds"] >= 120 and c["agents_free"] > 0


def _blank(c: dict) -> bool:
    digits = lambda s: "".join(ch for ch in s if ch.isdigit())[-10:]  # noqa: E731
    return c["ticket_requester"] == "blank" and digits(c["caller_number"]) == digits(c["number_on_file"])


def failed(c: dict) -> bool:
    return _one_way(c) or _refresh_drop(c) or _starved(c) or c["ticket_requester"] == "blank" or not c["answered"]


def _where(hit: list[dict], calls: list[dict], field: str) -> str:
    values = sorted({c[field] for c in hit})
    pool = [c for c in calls if c[field] in values]
    rest = len(calls) - len(pool)
    return f"{len(hit)} of {len(pool)} calls where {field} is {', '.join(values)}; {rest} other calls show none of it"


RULES = [
    {
        "match": _one_way,
        "cause": "Audio from the caller is blocked on the way to the agent",
        "layer": "Network",
        "owner": "IT Operations (firewall)",
        "evidence": lambda h, a: [_where(h, a, "site"), f"{h[0]['call_id']}: packets to agent {h[0]['packets_to_agent']}, packets from agent {h[0]['packets_from_agent']}"],
        "action": "Allow UDP 3478 in both directions from the VPN address pool to the contact-center media range.",
        "rollback": "Remove the new firewall rule.",
        "escalate": "Service desk, then network on call. Vendor case only if the rule is in place and audio is still one way.",
    },
    {
        "match": _refresh_drop,
        "cause": "The branch PBX refuses the carrier's session refresh and ends the call",
        "layer": "SIP signaling",
        "owner": "Telephony, with the carrier",
        "evidence": lambda h, a: [_where(h, a, "path"), f"Every dropped call lasts {max(c['seconds'] for c in h)} s; the PBX answered the re-INVITE with {h[0]['refresh_response']}"],
        "action": "Let the PBX accept the re-INVITE with the offered codec, or agree a refresh method with the carrier.",
        "rollback": "Restore the saved PBX trunk profile.",
        "escalate": "Telephony on call, then the carrier's trunk desk with two call IDs and the SIP trace.",
    },
    {
        "match": _starved,
        "cause": "No agent's routing profile serves the queue the callers are in",
        "layer": "Contact-center configuration",
        "owner": "Contact-center administrator",
        "evidence": lambda h, a: [_where(h, a, "queue"), f"{h[0]['call_id']}: waited {h[0]['wait_seconds']} s with {h[0]['agents_free']} agents free"],
        "action": "Add the queue to the agents' routing profile and give it a priority.",
        "rollback": "Remove the queue from the routing profile.",
        "escalate": "Contact-center administrator, then the queue's business owner.",
    },
    {
        "match": _blank,
        "cause": "The caller lookup compares phone numbers as text, so two formats of one number never match",
        "layer": "Integration",
        "owner": "Contact-center engineer",
        "evidence": lambda h, a: [_where(h, a, "path"), f"Call log {h[0]['caller_number']}, help desk {h[0]['number_on_file']}: same digits, lookup took {h[0]['lookup_ms']} ms, requester blank"],
        "action": "Compare the last ten digits of both numbers in the lookup function.",
        "rollback": "Deploy the previous version of the function.",
        "escalate": "Integration owner, then the help-desk vendor if the record search itself fails.",
    },
]


def diagnose(calls: list[dict]) -> list[dict]:
    findings = []
    for rule in RULES:
        hit = [c for c in calls if rule["match"](c)]
        if hit:
            finding = {k: rule[k] for k in ("cause", "layer", "owner", "action", "rollback", "escalate")}
            findings.append(finding | {"calls": len(hit), "evidence": rule["evidence"](hit, calls), "examples": [c["call_id"] for c in hit[:3]]})
    return findings
