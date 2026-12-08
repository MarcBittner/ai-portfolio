"""Post-move troubleshooting. Evidence lines get ids; rules name a cause when the evidence is decisive,
otherwise the model may propose one, and it only counts with an allowed cause and a real line id."""

from __future__ import annotations

import re

CAUSES = {
    "ebs-throughput": ("Data volume is at its provisioned IOPS or throughput",
                       "Raise gp3 IOPS/throughput (online change) and check the instance's own EBS limit."),
    "cpu-credits": ("Burstable instance ran out of CPU credits", "Move to a fixed-performance family (m6i or c6i)."),
    "memory-pressure": ("Memory pressure and paging", "Move to a memory-optimised size (r6i); cap SQL or IIS memory."),
    "lazy-load": ("Volume restored from a snapshot is still loading blocks",
                  "Enable Fast Snapshot Restore for the golden snapshot, or initialise the volume before it serves."),
    "boot-script": ("First-boot configuration did not run",
                    "Rebuild the image with EC2Launch v2 sysprep and read agent.log on the instance."),
    "time-or-domain": ("Clock skew or domain trust failure",
                       "Point Windows Time at 169.254.169.123 and rejoin or repair the domain secure channel."),
    "dns": ("Servers still resolve names through the old DNS",
            "Set VPC DHCP options and a Route 53 Resolver forwarding rule for the on-premises zone."),
    "network-path": ("A network path is blocked", "Check security groups, NACLs and routes with VPC Reachability Analyzer."),
}

RULES = [
    ("ebs-throughput", r"VolumeQueueLength[= ]+(?:[2-9]\d|\d{3,})|VolumeThroughputExceededCheck[= ]+1|IOPSExceededCheck[= ]+1"),
    ("cpu-credits", r"CPUCreditBalance[= ]+0\b"),
    ("memory-pressure", r"Committed Bytes In Use[= ]+(?:9\d|100)|Event 2004|low on virtual memory"),
    ("lazy-load", r"restored from snapshot|first read.*slow|initiali[sz]ation.*pending"),
    ("boot-script", r"EC2Launch.*(?:fail|error|skipp)|user ?data.*(?:not run|did not run|skipped)|sysprep.*(?:not|missing)"),
    ("time-or-domain", r"KRB_AP_ERR_SKEW|clock skew|trust relationship|Time-Service"),
    ("dns", r"DNS name does not exist|could not resolve|NXDOMAIN|Event 1014"),
    ("network-path", r"TcpTestSucceeded\s*:\s*False|connection timed out|error: 40\b"),
]

SAMPLES = {
    "overnight-batch": {
        "title": "Overnight research batch takes twice as long since the move",
        "ticket": "The nightly factor backtest finished at 3am on the old servers. On EC2 it finishes after 6am.",
        "lines": ["CPUUtilization= 22", "VolumeQueueLength= 41 on the data volume (gp3, 3000 IOPS)",
                  "VolumeThroughputExceededCheck= 1", "Committed Bytes In Use= 61"]},
    "login-failures": {
        "title": "Users cannot sign in to the portal after cutover",
        "ticket": "Windows authentication fails for everyone on one of the new web servers.",
        "lines": ["System: Time-Service event 36, clock has not synchronised for 86400 seconds",
                  "Security: Kerberos KRB_AP_ERR_SKEW", "TcpTestSucceeded : True to domain controller port 88"]},
    "morning-slow": {
        "title": "Reports are slow first thing after a rebuild",
        "ticket": "Right after a server is replaced the first report takes minutes, later ones are fast.",
        "lines": ["CPUUtilization= 12", "Data volume was restored from snapshot at 05:40", "Committed Bytes In Use= 48"]},
    "novel-wording": {
        "title": "Shares unreachable by their old names (nothing a rule matches)",
        "ticket": "The risk tool cannot find the file server by its usual name, but typing the IP address works.",
        "lines": ["Application: RiskTool error 'host unknown' for fileserver01.corp.example",
                  "CPUUtilization= 9"]},
    "vague": {
        "title": "Vague complaint (the desk should abstain)",
        "ticket": "The server feels slow sometimes.",
        "lines": ["CPUUtilization= 31", "Committed Bytes In Use= 52"]},
}


def numbered(lines: list[str]) -> dict[str, str]:
    return {f"L{i + 1}": line.strip()[:200] for i, line in enumerate(x for x in lines if x.strip()) if i < 12}


def rule_matches(evidence: dict[str, str]) -> dict[str, list[str]]:
    hits: dict[str, list[str]] = {}
    for cause, pattern in RULES:
        ids = [k for k, line in evidence.items() if re.search(pattern, line, re.I)]
        if ids:
            hits[cause] = ids
    return hits


def parse_proposal(reply: str, evidence: dict[str, str]) -> tuple[str, str] | None:
    """Accept 'cause | line id'; anything else is no answer."""
    causes = [c for c in CAUSES if re.search(rf"(?<![\w-]){c}(?![\w-])", reply.lower())]
    cited = [x for x in re.findall(r"\bL\d+\b", reply) if x in evidence]
    if len(causes) != 1 or not cited:
        return None
    return causes[0], cited[0]


def diagnose(ticket: str, lines: list[str], ask=None) -> dict:
    evidence = numbered(lines)
    hits = rule_matches(evidence)
    out = {"evidence": evidence, "tier": "", "label": "", "model_note": ""}

    def verdict(status: str, cause: str | None, cites: list[str], by: str) -> dict:
        title, fix = CAUSES[cause] if cause else ("Not enough evidence to name a cause", NEXT_STEPS)
        return {**out, "status": status, "cause": cause, "title": title, "fix": fix, "cites": cites, "by": by}

    if len(hits) == 1:
        cause, cites = next(iter(hits.items()))
        return verdict("confirmed", cause, cites, "rules")
    if ask is None:
        return verdict("abstain", None, [], "rules")
    try:
        reply, out["tier"], out["label"] = ask(ticket, evidence)
    except Exception as exc:  # any gateway failure leaves the rule verdict
        out["model_note"] = f"model unreachable ({type(exc).__name__}); rules only"
        return verdict("abstain", None, [], "rules")
    proposal = None if out["tier"] == "offline" else parse_proposal(reply, evidence)
    if proposal is None:
        out["model_note"] = f"model gave no usable cause: {reply.strip()[:120]!r}"
        return verdict("abstain", None, [], "rules")
    cause, cite = proposal
    if hits and cause not in hits:
        out["model_note"] = f"model proposed {cause}, which contradicts the matched rules"
        return verdict("abstain", None, [], "rules")
    return verdict("hypothesis", cause, [cite], "model")


NEXT_STEPS = ("Collect EBS queue length and exceeded checks, committed memory, the System event log "
              "and Test-NetConnection results for the failing dependency.")
