import json
import re
from pathlib import Path

DATA = Path(__file__).parent / "data"
SLA = {"high": 30, "medium": 90, "low": 180}
STATUS = {"pass": "meets baseline", "fail": "gap"}
APPROVED_ADMINS = {"administrator", "it-admins"}


def load(name: str):
    return json.loads((DATA / name).read_text())


HOSTS = load("hosts.json")


def _fw(h):
    off = [k for k, v in h["firewall"].items() if not v]
    return not off, "all profiles on" if not off else "off for: " + ", ".join(off)


def _admins(h):
    extra = [a for a in h["local_admins"] if a.lower() not in APPROVED_ADMINS]
    return not extra, "only approved members" if not extra else "unapproved: " + ", ".join(extra)


CONTROLS = [
    {"id": "W01", "title": "Disk encryption on the system drive", "severity": "high", "soc2": ["CC6.1"], "privacy": ["GDPR Art.32", "CCPA 1798.150"],
     "test": lambda h: (h["bitlocker"] == "On", f"BitLocker {h['bitlocker']}"),
     "standard": "Enable-BitLocker -MountPoint 'C:' -EncryptionMethod XtsAes256 -RecoveryPasswordProtector",
     "allow": ["Enable-BitLocker"], "owner": "IT operations"},
    {"id": "W02", "title": "Antivirus real-time protection on", "severity": "high", "soc2": ["CC6.8"], "privacy": ["GDPR Art.32"],
     "test": lambda h: (h["defender_realtime"], "real-time protection " + ("on" if h["defender_realtime"] else "off")),
     "standard": "Set-MpPreference -DisableRealtimeMonitoring $false",
     "allow": ["Set-MpPreference"], "owner": "IT operations"},
    {"id": "W03", "title": "Antivirus signatures current (7 days)", "severity": "medium", "soc2": ["CC6.8"], "privacy": [],
     "test": lambda h: (h["defender_sig_age_days"] <= 7, f"signatures {h['defender_sig_age_days']} days old"),
     "standard": "Update-MpSignature",
     "allow": ["Update-MpSignature"], "owner": "IT operations"},
    {"id": "W04", "title": "Host firewall on for every profile", "severity": "high", "soc2": ["CC6.6"], "privacy": ["GDPR Art.32"],
     "test": _fw, "standard": "Set-NetFirewallProfile -Profile Domain,Private,Public -Enabled True",
     "allow": ["Set-NetFirewallProfile"], "owner": "Security"},
    {"id": "W05", "title": "SMBv1 disabled", "severity": "high", "soc2": ["CC6.6", "CC7.1"], "privacy": ["GDPR Art.32"],
     "test": lambda h: (not h["smb1"], "SMBv1 " + ("enabled" if h["smb1"] else "disabled")),
     "standard": "Set-SmbServerConfiguration -EnableSMB1Protocol $false -Force",
     "allow": ["Set-SmbServerConfiguration"], "owner": "IT operations"},
    {"id": "W06", "title": "Remote Desktop requires network-level authentication", "severity": "high", "soc2": ["CC6.1", "CC6.6"], "privacy": ["GDPR Art.32"],
     "test": lambda h: (not h["rdp_enabled"] or h["rdp_nla"], "RDP " + ("off" if not h["rdp_enabled"] else "on, NLA " + ("required" if h["rdp_nla"] else "not required"))),
     "standard": "Set-ItemProperty -Path 'HKLM:\\SYSTEM\\CurrentControlSet\\Control\\Terminal Server\\WinStations\\RDP-Tcp' -Name UserAuthentication -Value 1",
     "allow": ["Set-ItemProperty"], "owner": "IT operations"},
    {"id": "W07", "title": "Local administrator password managed (LAPS)", "severity": "medium", "soc2": ["CC6.1", "CC6.2"], "privacy": [],
     "test": lambda h: (h["laps"], "LAPS " + ("active" if h["laps"] else "not active")),
     "standard": "Set-ItemProperty -Path 'HKLM:\\SOFTWARE\\Policies\\Microsoft Services\\AdmPwd' -Name AdmPwdEnabled -Value 1",
     "allow": ["Set-ItemProperty", "New-Item"], "owner": "Identity"},
    {"id": "W08", "title": "Local Administrators group limited to approved members", "severity": "high", "soc2": ["CC6.2", "CC6.3"], "privacy": ["GDPR Art.32"],
     "test": _admins, "standard": "Get-LocalGroupMember -Group 'Administrators' | Where-Object { $_.Name -notmatch 'Administrator|IT-Admins' } | Remove-LocalGroupMember -Group 'Administrators' -WhatIf",
     "allow": ["Get-LocalGroupMember", "Where-Object", "Remove-LocalGroupMember"], "owner": "Identity"},
    {"id": "W09", "title": "Password length 12+ and account lockout set", "severity": "medium", "soc2": ["CC6.1"], "privacy": ["GDPR Art.32"],
     "test": lambda h: (h["min_password_length"] >= 12 and 0 < h["lockout_threshold"] <= 10,
                        f"min length {h['min_password_length']}, lockout after {h['lockout_threshold'] or 'never'}"),
     "standard": "net accounts /minpwlen:12 /lockoutthreshold:5",
     "allow": ["net"], "owner": "Identity"},
    {"id": "W10", "title": "Security patches applied within 30 days", "severity": "high", "soc2": ["CC7.1"], "privacy": ["GDPR Art.32", "CCPA 1798.150"],
     "test": lambda h: (h["last_patch_days"] <= 30, f"last patch {h['last_patch_days']} days ago"),
     "standard": "Install-WindowsUpdate -AcceptAll -AutoReboot:$false",
     "allow": ["Install-WindowsUpdate"], "owner": "IT operations"},
    {"id": "W11", "title": "PowerShell script-block logging on", "severity": "medium", "soc2": ["CC7.2"], "privacy": [],
     "test": lambda h: (h["scriptblock_logging"], "script-block logging " + ("on" if h["scriptblock_logging"] else "off")),
     "standard": "Set-ItemProperty -Path 'HKLM:\\SOFTWARE\\Policies\\Microsoft\\Windows\\PowerShell\\ScriptBlockLogging' -Name EnableScriptBlockLogging -Value 1",
     "allow": ["Set-ItemProperty", "New-Item"], "owner": "Security"},
    {"id": "W12", "title": "Logon failures audited", "severity": "low", "soc2": ["CC7.2"], "privacy": [],
     "test": lambda h: ("Failure" in h["audit_logon"], f"logon audit: {h['audit_logon']}"),
     "standard": "auditpol /set /subcategory:'Logon' /success:enable /failure:enable",
     "allow": ["auditpol"], "owner": "Security"},
    {"id": "W13", "title": "TLS 1.0 disabled", "severity": "medium", "soc2": ["CC6.7"], "privacy": ["GDPR Art.32"],
     "test": lambda h: (not h["tls10"], "TLS 1.0 " + ("enabled" if h["tls10"] else "disabled")),
     "standard": "Set-ItemProperty -Path 'HKLM:\\SYSTEM\\CurrentControlSet\\Control\\SecurityProviders\\SCHANNEL\\Protocols\\TLS 1.0\\Server' -Name Enabled -Value 0",
     "allow": ["Set-ItemProperty", "New-Item"], "owner": "IT operations"},
]
BY_ID = {c["id"]: c for c in CONTROLS}

REQUIRED = ("name", "bitlocker", "defender_realtime", "defender_sig_age_days", "firewall", "smb1", "rdp_enabled", "rdp_nla",
            "laps", "local_admins", "min_password_length", "lockout_threshold", "last_patch_days", "scriptblock_logging",
            "audit_logon", "tls10")


def validate_host(h) -> str | None:
    if not isinstance(h, dict):
        return "host export must be a JSON object"
    missing = [k for k in REQUIRED if k not in h]
    if missing:
        return "missing fields: " + ", ".join(missing)
    if not isinstance(h["firewall"], dict) or not isinstance(h["local_admins"], list):
        return "firewall must be an object and local_admins a list"
    return None


def _view(c):
    return {k: c[k] for k in ("id", "title", "severity", "soc2", "privacy", "owner", "standard")}


def assess(host: dict, fixed: set[str] | frozenset = frozenset()) -> dict:
    findings = []
    for c in CONTROLS:
        ok, observed = c["test"](host)
        simulated = False
        if not ok and c["id"] in fixed:
            ok, observed, simulated = True, "meets baseline after approved change (simulated, not run)", True
        findings.append(_view(c) | {"status": "pass" if ok else "fail", "observed": observed, "simulated": simulated,
                                    "due_days": None if ok else SLA[c["severity"]]})
    fails = [f for f in findings if f["status"] == "fail"]
    return {"host": {k: host.get(k, "") for k in ("name", "title", "os", "role")}, "findings": findings,
            "summary": {"controls": len(findings), "pass": len(findings) - len(fails), "fail": len(fails),
                        "by_severity": {s: sum(1 for f in fails if f["severity"] == s) for s in SLA},
                        "soc2_gaps": sorted({x for f in fails for x in f["soc2"]})}}


IDS = re.compile(r"\bW\d{2}\b")
