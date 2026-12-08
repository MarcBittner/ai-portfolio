"""SOC 2 Trust Services Criteria the findings map to. The mapping is a worked example of the evidence an
auditor asks for, not an audit opinion."""

from __future__ import annotations

CONTROLS = {
    "CC6.6": ("Boundary protection", "Network paths into the system are limited to what is authorised; a fix must not widen them."),
    "CC6.7": ("Data in transit", "Data moving over public or partner networks is protected and only reaches authorised parties."),
    "CC7.2": ("Monitoring", "Anomalies in system components are detected; a failure that nothing alerted on is a monitoring gap."),
    "CC7.4": ("Incident response", "Security and availability incidents are recorded, analysed and resolved with evidence."),
    "CC8.1": ("Change management", "Infrastructure changes are authorised, reviewed and approved before they are applied."),
}

BY_CAUSE: dict[str, list[tuple[str, str]]] = {
    "security_group_missing_ingress": [
        ("CC6.6", "The database tier must be reachable only from the app tier; the fix is a scoped security-group rule, never an open CIDR."),
        ("CC8.1", "The last deploy removed an access path; the repair goes through a reviewed change set."),
        ("CC7.4", "This record, with the rejected flow lines, is the incident evidence.")],
    "nacl_blocks_ephemeral_return": [
        ("CC6.6", "A stateless NACL is a boundary control; the repair keeps it deny-by-default and only adds the return port range."),
        ("CC8.1", "The NACL entry was changed without a return-path test; add one to the change checklist."),
        ("CC7.4", "This record, with the ACCEPT and REJECT flow pair, is the incident evidence.")],
    "tls_certificate_expired": [
        ("CC6.7", "An expired certificate breaks authenticated transport; the repair renews it, it does not downgrade the listener."),
        ("CC7.2", "Nothing alerted before expiry or on the failed auto-renewal: add an expiry alarm."),
        ("CC7.4", "This record, with the certificate dates and failed handshakes, is the incident evidence.")],
    "pmtud_blackhole_vpn": [
        ("CC6.7", "The partner VPN protects data in transit; the repair keeps the tunnel and clamps TCP MSS on our edge."),
        ("CC7.4", "This record, with the capture lines, is the incident evidence and supports the note to the partner."),
        ("CC8.1", "The edge change is made under change control, then verified with a repeat download.")],
    "stale_dns_record": [
        ("CC8.1", "The replacement of the load balancer did not update the record that points at it; tie the two in one stack."),
        ("CC7.4", "This record, with the resolver log and stack output, is the incident evidence.")],
    "waf_blocks_partner": [
        ("CC6.6", "The WAF stays on for everyone else; the exception is narrow (partner range, one path, one rule)."),
        ("CC7.2", "Blocks from a known partner range should alert; they were only visible in the WAF log."),
        ("CC7.4", "This record, with the blocked requests, is the incident evidence.")],
}


def for_cause(cause: str) -> list[dict]:
    return [{"id": cid, "name": CONTROLS[cid][0], "criterion": CONTROLS[cid][1], "why": why} for cid, why in BY_CAUSE.get(cause, [])]


def lookup(cid: str) -> dict | None:
    if cid not in CONTROLS:
        return None
    return {"id": cid, "name": CONTROLS[cid][0], "criterion": CONTROLS[cid][1]}
