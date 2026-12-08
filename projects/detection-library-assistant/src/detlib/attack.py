"""A small ATT&CK subset (Windows-centric) with the behaviour hints used to extract techniques from reports and to template rules."""

TACTICS = ["Execution", "Persistence", "Defense Evasion", "Credential Access", "Discovery", "Lateral Movement", "Command and Control", "Exfiltration", "Impact"]

# id, name, tactic, keywords found in prose, template selection used when the model's draft is refused
TECHNIQUES: list[dict] = [
    {"id": "T1059.001", "name": "PowerShell", "tactic": "Execution", "kw": ["powershell", "encoded command", "download cradle"]},
    {"id": "T1059.003", "name": "Windows Command Shell", "tactic": "Execution", "kw": ["cmd.exe", "command shell"]},
    {"id": "T1047", "name": "Windows Management Instrumentation", "tactic": "Execution", "kw": ["wmic", "wmi "]},
    {"id": "T1053.005", "name": "Scheduled Task", "tactic": "Execution", "kw": ["schtasks", "scheduled task"]},
    {"id": "T1204.002", "name": "Malicious File", "tactic": "Execution", "kw": ["macro", "malicious document", "attachment"]},
    {"id": "T1547.001", "name": "Registry Run Keys / Startup Folder", "tactic": "Persistence", "kw": ["run key", "currentversion\\run"]},
    {"id": "T1136.001", "name": "Local Account", "tactic": "Persistence", "kw": ["new local account", "net user"]},
    {"id": "T1218.011", "name": "Rundll32", "tactic": "Defense Evasion", "kw": ["rundll32"]},
    {"id": "T1218.005", "name": "Mshta", "tactic": "Defense Evasion", "kw": ["mshta", ".hta"],
     "template": {"title": "Mshta fetching remote content", "selection": {"Image|endswith": ["\\mshta.exe"], "CommandLine|contains": ["http://", "https://"]}}},
    {"id": "T1070.001", "name": "Clear Windows Event Logs", "tactic": "Defense Evasion", "kw": ["wevtutil", "clear the event log", "cleared event logs"],
     "template": {"title": "Windows event log cleared with wevtutil", "selection": {"Image|endswith": ["\\wevtutil.exe"], "CommandLine|contains": [" cl "]}}},
    {"id": "T1562.001", "name": "Disable or Modify Tools", "tactic": "Defense Evasion", "kw": ["disable defender", "set-mppreference", "tamper"],
     "template": {"title": "Defender real-time monitoring disabled", "selection": {"CommandLine|contains": ["Set-MpPreference", "DisableRealtimeMonitoring"]}}},
    {"id": "T1003.001", "name": "LSASS Memory", "tactic": "Credential Access", "kw": ["lsass", "minidump", "credential dump"],
     "template": {"title": "LSASS memory dumped with comsvcs or procdump", "selection": {"CommandLine|contains": ["lsass", "MiniDump"]}}},
    {"id": "T1003.003", "name": "NTDS", "tactic": "Credential Access", "kw": ["ntds.dit", "ntdsutil"]},
    {"id": "T1110.003", "name": "Password Spraying", "tactic": "Credential Access", "kw": ["password spray"]},
    {"id": "T1087.001", "name": "Local Account Discovery", "tactic": "Discovery", "kw": ["account discovery"]},
    {"id": "T1018", "name": "Remote System Discovery", "tactic": "Discovery", "kw": ["net view", "nltest", "remote system discovery"]},
    {"id": "T1082", "name": "System Information Discovery", "tactic": "Discovery", "kw": ["systeminfo"]},
    {"id": "T1021.002", "name": "SMB/Windows Admin Shares", "tactic": "Lateral Movement", "kw": ["admin share", "psexec", "c$"]},
    {"id": "T1021.001", "name": "Remote Desktop Protocol", "tactic": "Lateral Movement", "kw": ["rdp", "remote desktop"]},
    {"id": "T1105", "name": "Ingress Tool Transfer", "tactic": "Command and Control", "kw": ["certutil", "urlcache", "second stage", "tool transfer"]},
    {"id": "T1071.001", "name": "Web Protocols", "tactic": "Command and Control", "kw": ["https beacon", "web protocol"]},
    {"id": "T1567", "name": "Exfiltration Over Web Service", "tactic": "Exfiltration", "kw": ["exfiltrat"]},
    {"id": "T1490", "name": "Inhibit System Recovery", "tactic": "Impact", "kw": ["vssadmin", "shadow cop", "recovery"]},
    {"id": "T1562.008", "name": "Disable Cloud Logs", "tactic": "Defense Evasion", "kw": ["stoplogging", "cloudtrail"]},
]
BY_ID = {t["id"]: t for t in TECHNIQUES}
