"""Invented call records. A record holds only what a call log shows; the settings decide what happens to each call."""

CALLS = 48
SITES = ("Head office", "Remote (VPN)", "Branch")


def _record(i: int) -> dict:
    site = SITES[i % 3]
    seconds = 120 + (i * 173) % 1500
    return {
        "call_id": f"C-{7000 + i}",
        "site": site,
        "path": "sip-trunk" if site == "Branch" else "softphone",
        "queue": ("Member services", "Claims", "Provider line")[(i // 3 + i) % 3],
        "seconds": seconds,
        "packets_to_agent": seconds * 50,
        "packets_from_agent": seconds * 50,
        "ended_by": "caller" if i % 2 else "agent",
        "refresh_response": 200 if site == "Branch" and seconds >= 900 else None,
        "answered": True,
        "wait_seconds": 8 + (i * 7) % 60,
        "agents_free": 1 + i % 4,
        "caller_number": f"+1555010{i:04d}"[:12],
        "number_on_file": f"(555) 010-{i % 100:02d}{(i * 3) % 100:02d}",
        "lookup_ms": 180 + (i * 37) % 900,
        "ticket_requester": "matched",
    }


def _one_way_audio(call: dict, s: dict) -> None:
    if call["site"] == "Remote (VPN)" and s["vpn_udp_3478"] == "blocked":
        call["packets_to_agent"] = 0


def _session_refresh(call: dict, s: dict) -> None:
    if call["path"] == "sip-trunk" and call["seconds"] >= 900 and s["session_refresh"] == "reject":
        call.update(seconds=900, packets_to_agent=45000, packets_from_agent=45000, ended_by="pbx", refresh_response=488)


def _routing_profile(call: dict, s: dict) -> None:
    if call["queue"] == "Claims" and s["profile_queues"] == "without Claims":
        call.update(answered=False, seconds=0, packets_to_agent=0, packets_from_agent=0, ended_by="caller",
                    wait_seconds=600, agents_free=int(s["agents_on_shift"]) - 3, refresh_response=None)


def _screen_pop(call: dict, s: dict) -> None:
    if s["number_match"] == "exact text" and call["path"] == "softphone":
        call["ticket_requester"] = "blank"


TICKETS = {
    "one-way-audio": {
        "title": "Remote agents cannot hear callers",
        "report": "Since Monday's firewall change, some agents say the caller can hear them but they hear nothing.",
        "apply": _one_way_audio,
        "settings": [
            {"key": "vpn_udp_3478", "label": "VPN firewall: UDP 3478 (softphone media)", "options": ["blocked", "allowed"]},
            {"key": "jitter_buffer_ms", "label": "Softphone jitter buffer (ms)", "options": ["40", "120"]},
        ],
        "path": ["Caller", "Carrier", "Contact flow", "Queue", "Media: UDP 3478", "Agent softphone"],
        "failover": "While the rule is wrong, agents on VPN take calls on their desk-phone number.",
    },
    "drops-at-15-min": {
        "title": "Long calls drop at the branch",
        "report": "The branch says long calls cut off. Short calls are fine. It started after the carrier moved the trunk.",
        "apply": _session_refresh,
        "settings": [
            {"key": "session_refresh", "label": "Branch PBX: carrier's session refresh (re-INVITE)", "options": ["reject", "accept"]},
            {"key": "max_call_hours", "label": "Branch PBX: longest allowed call (hours)", "options": ["2", "4"]},
        ],
        "path": ["Caller", "Carrier", "SIP trunk", "Branch PBX", "Agent phone"],
        "failover": "If the trunk fails, the carrier forwards the branch number to the contact-center queue.",
    },
    "claims-unanswered": {
        "title": "Claims callers wait and hang up",
        "report": "Callers to Claims hold for ten minutes while agents show as available.",
        "apply": _routing_profile,
        "settings": [
            {"key": "profile_queues", "label": "Agents' routing profile", "options": ["without Claims", "with Claims"]},
            {"key": "agents_on_shift", "label": "Agents on shift", "options": ["6", "9"]},
        ],
        "path": ["Caller", "Carrier", "Contact flow", "Queue: Claims", "Routing profile", "Agent softphone"],
        "failover": "Contact flow sends a Claims caller to the overflow queue after 120 seconds.",
    },
    "blank-tickets": {
        "title": "Tickets open with no requester",
        "report": "Each call should open a help-desk ticket for the known caller. Many tickets have a blank requester.",
        "apply": _screen_pop,
        "settings": [
            {"key": "number_match", "label": "Lookup function: how phone numbers are compared", "options": ["exact text", "digits only"]},
            {"key": "lambda_timeout_s", "label": "Lookup function timeout (seconds)", "options": ["3", "8"]},
        ],
        "path": ["Caller", "Contact flow", "Lookup function", "Help-desk ticket", "Agent screen"],
        "failover": "If the lookup fails, the call still reaches the queue and the agent searches by hand.",
    },
}


def replay(ticket: str, settings: dict) -> list[dict]:
    calls = []
    for i in range(CALLS):
        call = _record(i)
        TICKETS[ticket]["apply"](call, settings)
        calls.append(call)
    return calls
