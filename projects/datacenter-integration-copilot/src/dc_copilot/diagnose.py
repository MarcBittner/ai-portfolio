"""Packet-summary log -> root cause. Rules decide; a model may only rephrase (and is checked)."""

from __future__ import annotations

import re
from typing import Any

from . import llm

CAUSES = {
    "dns_failure": "Name resolution fails, so the collector never gets an address for the device.",
    "vlan_mismatch": "The device never answers ARP: it is on a different VLAN or subnet than the network plan says.",
    "firewall_block": "A firewall drops the collector's traffic before it reaches the device.",
    "port_closed": "The device host answers but nothing listens on the protocol port (TCP reset).",
    "snmp_auth": "The device rejects the SNMP credentials (community string or user).",
    "modbus_register_map": "The device answers, but the register address in the mapping does not exist on it.",
    "modbus_unit_id": "The gateway cannot reach the Modbus unit id the collector asks for.",
    "bacnet_broadcast": "BACnet Who-Is is broadcast across a routed boundary and never reaches the device.",
    "mtu": "Packets are fragmented or dropped by a smaller MTU on the path.",
    "healthy": "The device answers correctly; the integration path works.",
    "inconclusive": "The log has no signature of a known failure; capture on both sides of the path.",
}
PRIORITY = [
    "dns_failure",
    "vlan_mismatch",
    "firewall_block",
    "mtu",
    "port_closed",
    "bacnet_broadcast",
    "snmp_auth",
    "modbus_unit_id",
    "modbus_register_map",
]

_RULES: dict[str, re.Pattern[str]] = {
    "dns_failure": re.compile(r"\bDNS\b.*(NXDOMAIN|SERVFAIL|timeout)", re.I),
    "vlan_mismatch": re.compile(r"ARP who-has (\S+) tell \S+.*no reply|ARP .*unanswered", re.I),
    "firewall_block": re.compile(
        r"\bFW drop\b.*?(\d+\.\d+\.\d+\.\d+)\s*>\s*(\d+\.\d+\.\d+\.\d+):(\d+)/(tcp|udp)", re.I
    ),
    "mtu": re.compile(r"ICMP .*frag-needed|fragmentation needed", re.I),
    "port_closed": re.compile(r"\bTCP \S+ > \S+ RST\b", re.I),
    "bacnet_broadcast": re.compile(r"BACNET Who-Is broadcast.*no I-Am", re.I),
    "snmp_auth": re.compile(r"SNMP .*(authenticationFailure|auth-fail|usmStatsWrongDigests)", re.I),
    "modbus_unit_id": re.compile(r"MODBUS resp .*exception=0B", re.I),
    "modbus_register_map": re.compile(r"MODBUS resp .*exception=02", re.I),
}
_OK = re.compile(r"SYN-ACK|get-response ok|ComplexAck ok|resp unit=\d+ fc=\d+ ok|I-Am", re.I)


def _fix(cause: str, evidence: list[dict[str, Any]], lines: list[str]) -> str:
    text = "\n".join(e["line"] for e in evidence)
    if cause == "firewall_block":
        m = _RULES["firewall_block"].search(text)
        if m:
            return (
                f"Ask the network team for a rule allowing {m.group(4)}/{m.group(3)} from {m.group(1)} to "
                f"{m.group(2)}, restricted to the collector as source."
            )
    if cause == "dns_failure":
        m = re.search(r"query (\S+)", text)
        return (
            f"Add an A record for {m.group(1)} or point the device at its IP; check the resolver is reachable from the collector."
            if m
            else "Fix the A record or reach the resolver from the collector VLAN."
        )
    fixes = {
        "vlan_mismatch": "Confirm the switch port VLAN for the device and the subnet in the network plan.",
        "port_closed": "Check the device's protocol service is enabled and on the configured port.",
        "snmp_auth": "Confirm the community string or SNMPv3 user with the customer and update the credentials.",
        "modbus_register_map": "Use the register map for this exact firmware; re-read the vendor sheet for the address.",
        "modbus_unit_id": "Set the unit id the serial gateway forwards to this device.",
        "bacnet_broadcast": "Register the collector as a foreign device with the BBMD, or poll by unicast address.",
        "mtu": "Lower the poll payload or fix the path MTU on the tagged link.",
        "healthy": "No action; add the device to the validated integration.",
        "inconclusive": "Capture on the collector and on the device VLAN and compare.",
    }
    return fixes[cause]


def diagnose(log_text: str) -> dict[str, Any]:
    lines = [ln for ln in (s.strip() for s in log_text.splitlines()) if ln]
    found: dict[str, list[dict[str, Any]]] = {}
    for i, ln in enumerate(lines, 1):
        for cause, rx in _RULES.items():
            if rx.search(ln):
                found.setdefault(cause, []).append({"n": i, "line": ln})
    if (
        "firewall_block" not in found
        and any("SYN retransmit" in ln for ln in lines)
        and "port_closed" not in found
    ):
        found["inconclusive_syn"] = []
    ranked = [c for c in PRIORITY if c in found]
    if ranked:
        cause = ranked[0]
        evidence = found[cause][:3]
        secondary = ranked[1:]
        confidence = (
            "high"
            if len(found[cause]) >= 2
            or cause in ("dns_failure", "snmp_auth", "modbus_register_map")
            else "medium"
        )
    elif any(_OK.search(ln) for ln in lines):
        cause, evidence, secondary, confidence = (
            "healthy",
            [{"n": i, "line": ln} for i, ln in enumerate(lines, 1) if _OK.search(ln)][:2],
            [],
            "high",
        )
    else:
        cause, evidence, secondary, confidence = "inconclusive", [], [], "low"
    return {
        "cause": cause,
        "meaning": CAUSES[cause],
        "confidence": confidence,
        "evidence": evidence,
        "also_seen": secondary,
        "fix": _fix(cause, evidence, lines),
    }


def narrate(result: dict[str, Any], visitor: str = "") -> dict[str, Any]:
    """Field-engineer wording from the model, kept only if it states the code's cause and cites its evidence."""
    base = f"{result['meaning']} {result['fix']}"
    if not llm.enabled() or result["cause"] in ("healthy", "inconclusive"):
        return {"text": base, "source": llm.source_label(None)}
    ev = "; ".join(e["line"] for e in result["evidence"])
    reply = llm.chat(
        "You write two-sentence field notes for a data-center integration engineer. "
        "State the cause given, mention the evidence line, then the fix. No other causes.",
        f"Cause: {result['cause']} ({result['meaning']})\nEvidence: {ev}\nFix: {result['fix']}",
        visitor,
        200,
    )
    tokens = set(re.findall(r"\d+\.\d+\.\d+\.\d+|:\d+", ev))
    if reply and tokens and any(t.lstrip(":") in reply.text for t in tokens):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None)}
