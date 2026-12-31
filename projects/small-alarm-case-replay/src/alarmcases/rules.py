"""The 20 made-up detection rules: plain name, MITRE ATT&CK technique and starting points.

Names of techniques are as read at https://attack.mitre.org. `weight` is only how often a rule
fires on ordinary work in the made-up week.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    key: str
    name: str
    technique: str
    technique_name: str
    points: int
    weight: int


RULES = {
    r.key: r
    for r in (
        Rule("wrong_passwords", "Several wrong passwords", "T1110", "Brute Force", 10, 160),
        Rule("powershell", "Windows script run (PowerShell)", "T1059.001", "PowerShell", 15, 190),
        Rule("new_place", "Sign-in from a new place", "T1078", "Valid Accounts", 15, 100),
        Rule("cloud_upload", "Large upload to a file-sharing site", "T1567.002", "Exfiltration to Cloud Storage", 35, 15),
        Rule("outside_attachment", "Attachment from outside opened", "T1566.001", "Spearphishing Attachment", 10, 20),
        Rule("signin_prompts", "Repeated sign-in prompts on a phone", "T1621",
             "Multi-Factor Authentication Request Generation", 20, 9),
        Rule("remote_desktop", "Remote desktop sign-in", "T1021.001", "Remote Desktop Protocol", 10, 40),
        Rule("scheduled_task", "New scheduled task", "T1053.005", "Scheduled Task", 15, 14),
        Rule("account_lookup", "List of accounts looked up", "T1087", "Account Discovery", 15, 12),
        Rule("computer_lookup", "Other computers looked up", "T1018", "Remote System Discovery", 15, 12),
        Rule("network_scan", "Many network ports probed", "T1046", "Network Service Discovery", 20, 7),
        Rule("download", "Program downloaded from the internet", "T1105", "Ingress Tool Transfer", 15, 12),
        Rule("folder_listing", "Many folders listed", "T1083", "File and Directory Discovery", 10, 14),
        Rule("zip_files", "Many files packed into an archive", "T1560", "Archive Collected Data", 30, 9),
        Rule("regular_calls", "Web calls at fixed intervals", "T1071.001", "Web Protocols", 20, 8),
        Rule("autostart", "Program set to start at sign-in", "T1547.001", "Registry Run Keys / Startup Folder", 20, 7),
        Rule("mail_forward", "Mail forwarding rule added", "T1114.003", "Email Forwarding Rule", 30, 3),
        Rule("password_spray", "One password tried on many accounts", "T1110.003", "Password Spraying", 30, 2),
        Rule("password_memory", "Password memory read", "T1003.001", "LSASS Memory", 40, 1),
        Rule("recovery_off", "Backups or recovery switched off", "T1490", "Inhibit System Recovery", 50, 1),
    )
}
POINTS = {key: rule.points for key, rule in RULES.items()}
LINE = 75
