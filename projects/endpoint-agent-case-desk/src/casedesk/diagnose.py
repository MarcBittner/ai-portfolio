"""Match known faults against the log lines of a Windows endpoint. Every finding quotes the lines it rests on."""
import re

RULES = [
    {
        "id": "av-quarantine",
        "title": "Endpoint security quarantined the RMM agent",
        "need": [r"(bitdefender|sentinelone).*(quarantin|killed|blocked).*rmmagent"],
        "cause": "The security product treats the agent program as a threat, so the service cannot start.",
        "checks": ["Get-Service RMMAgent, EPSecurityService, SentinelAgent",
                   "Get-ChildItem 'C:\\Program Files\\RmmAgent'"],
        "fix": ["Confirm the file hash matches the released agent",
                "Ask the partner to approve an exclusion for the agent folder in the security console",
                "Restore the file from quarantine and start the service"],
        "defect": False,
    },
    {
        "id": "two-engines",
        "title": "SentinelOne and Bitdefender are both protecting this machine",
        "need": [r"EPSecurityService\s+Running", r"SentinelAgent\s+Running"],
        "cause": "Two real-time engines scan each other's work, which drives CPU up and locks files.",
        "checks": ["Get-Service EPSecurityService, SentinelAgent",
                   "Get-Process | Sort-Object CPU -Descending | Select-Object -First 8"],
        "fix": ["Agree with the partner which product stays on this device",
                "Remove the other through its own console, then restart"],
        "defect": False,
    },
    {
        "id": "checkin-blocked",
        "title": "The agent cannot reach the RMM server through the network",
        "need": [r"407 Proxy Authentication|TLS handshake failed|certificate chain not trusted"],
        "cause": "A proxy or TLS inspection device is stopping the agent's check-in.",
        "checks": ["Test-NetConnection rmm.example.net -Port 443", "netsh winhttp show proxy"],
        "fix": ["Ask the partner's network owner to allow the agent's address without inspection",
                "Set the proxy account on the agent if the proxy requires one"],
        "defect": False,
    },
    {
        "id": "disk-full",
        "title": "Windows patches fail because the system drive is full",
        "need": [r"0x80070070|not enough space on the disk"],
        "cause": "The update cannot unpack. Retrying the patch will fail until space is freed.",
        "checks": ["Get-PSDrive C", "Get-WinEvent -LogName System -MaxEvents 50"],
        "fix": ["Agree what may be cleared, then free space on C:", "Re-run the patch job for this device only"],
        "defect": False,
    },
    {
        "id": "upgrade-rollback",
        "title": "Agent upgrade rolls back and leaves the old service stopped",
        "need": [r"upgrade to \S+ rolled back", r"\b1603\b|file in use"],
        "cause": "The installer cannot replace a file that is in use. This looks like a fault in the product.",
        "checks": ["Get-Service RMMAgent", "Get-WinEvent -LogName Application -ProviderName MsiInstaller -MaxEvents 20"],
        "fix": ["Start the previous agent service so the device is managed again",
                "Hold further upgrades for this partner until development confirms a fix"],
        "defect": True,
    },
    {
        "id": "s1-token",
        "title": "SentinelOne agent cannot register: the site token is rejected",
        "need": [r"sentinel.*site token.*(invalid|expired|rejected)"],
        "cause": "The agent was installed with a token from another or a retired site, so it never reports.",
        "checks": ["Get-Service SentinelAgent", "sentinelctl.exe status"],
        "fix": ["Ask the partner for the current site token", "Re-register or reinstall the agent with that token"],
        "defect": False,
    },
]

STOPPED = {
    "id": "service-stopped",
    "title": "The RMM agent service is stopped, with no cause in these lines",
    "need": [r"RMMAgent\s+(Stopped|terminated unexpectedly)"],
    "cause": "The service is down but nothing here says why.",
    "checks": ["Get-Service RMMAgent", "Get-WinEvent -LogName System -MaxEvents 50"],
    "fix": ["Collect the event log around the stop time before restarting"],
    "defect": False,
}

COLLECT = ["The agent log for the hour around the fault",
           "Get-Service for the RMM, SentinelOne and Bitdefender services",
           "Get-WinEvent -LogName System -MaxEvents 100"]


def _match(rule: dict, lines: list[str]) -> list[dict] | None:
    found: dict[int, str] = {}
    for pattern in rule["need"]:
        hits = [(i, line) for i, line in enumerate(lines, 1) if re.search(pattern, line, re.IGNORECASE)]
        if not hits:
            return None
        found.update(hits[:3])
    return [{"line": i, "text": t.strip()} for i, t in sorted(found.items())]


def diagnose(log: str) -> dict:
    lines = [line[:400] for line in log.splitlines()[:400]]
    findings = []
    for rule in RULES:
        if evidence := _match(rule, lines):
            findings.append({k: v for k, v in rule.items() if k != "need"} | {"evidence": evidence})
    if not findings and (evidence := _match(STOPPED, lines)):
        findings.append({k: v for k, v in STOPPED.items() if k != "need"} | {"evidence": evidence})
    return {"findings": findings, "collect": [] if findings else COLLECT}
