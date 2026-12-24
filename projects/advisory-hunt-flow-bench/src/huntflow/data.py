"""Invented environment: technique cards, telemetry, assets, advisories. Domains use .example, addresses use documentation ranges."""

TECHNIQUES = [
    ("T1566.001", "Spearphishing attachment", ["phishing", "attachment", "invoice", "macro", "lure", "email"],
     "Adversaries send email with a malicious attached document that the victim opens, often enabling a macro."),
    ("T1059.001", "PowerShell", ["powershell", "encodedcommand", "script", "iex", "base64"],
     "Adversaries run PowerShell commands and scripts, often base64 encoded, to execute code."),
    ("T1053.005", "Scheduled task", ["scheduled", "task", "schtasks", "persistence", "logon"],
     "Adversaries create scheduled tasks so their program starts again after logon or on a timer."),
    ("T1003.001", "LSASS memory dumping", ["lsass", "credential", "dump", "comsvcs", "minidump"],
     "Adversaries dump the memory of the LSASS process to steal credentials and password hashes."),
    ("T1021.001", "Remote Desktop lateral movement", ["rdp", "remote", "desktop", "lateral", "3389"],
     "Adversaries move between hosts by logging in over Remote Desktop with stolen accounts."),
    ("T1071.001", "Command and control over web protocols", ["beacon", "https", "c2", "command", "control", "callback"],
     "Implants beacon to a command server over HTTP or HTTPS to receive instructions."),
    ("T1567.002", "Exfiltration to cloud storage", ["exfiltration", "upload", "rclone", "cloud", "storage"],
     "Adversaries upload stolen files to a cloud storage service, for example with rclone."),
    ("T1486", "Data encrypted for impact", ["ransomware", "encrypt", "ransom", "note", "extension"],
     "Adversaries encrypt files on many hosts and leave a ransom note."),
    ("T1490", "Inhibit system recovery", ["vssadmin", "shadow", "copies", "delete", "backup", "recovery"],
     "Adversaries delete shadow copies and backups so victims cannot restore files."),
    ("T1110.003", "Password spraying", ["spray", "password", "failed", "logins", "accounts"],
     "Adversaries try a few common passwords against many accounts to avoid lockout."),
    ("T1190", "Exploit a public-facing application", ["exploit", "vulnerability", "webshell", "internet-facing", "cve", "server"],
     "Adversaries exploit a flaw in an internet-facing application or server to get a foothold."),
    ("T1562.001", "Disable security tools", ["disable", "defender", "antivirus", "edr", "tamper"],
     "Adversaries turn off antivirus or endpoint sensors to avoid detection."),
]

ALLOWLIST = {"files.cloudshare.example", "login.corpsso.example"}

ASSETS = {
    "FIN-LT-07": {"role": "finance laptop", "critical": False},
    "HR-LT-02": {"role": "HR laptop", "critical": False},
    "ENG-WS-11": {"role": "engineering workstation", "critical": False},
    "POS-GW-01": {"role": "store payment gateway", "critical": True},
    "DC-01": {"role": "domain controller", "critical": True},
}

# (id, host, type, value, detail)
EVENTS = [
    ("e01", "FIN-LT-07", "dns", "cdn-update-sync.example", "resolved by outlook.exe child"),
    ("e02", "FIN-LT-07", "process", "T1059.001", "powershell -EncodedCommand started by winword.exe"),
    ("e03", "FIN-LT-07", "process", "T1053.005", "schtasks /create /tn Updater /sc onlogon"),
    ("e04", "FIN-LT-07", "netconn", "203.0.113.44", "HTTPS every 60s"),
    ("e05", "DC-01", "process", "T1003.001", "comsvcs.dll MiniDump of lsass.exe"),
    ("e06", "DC-01", "logon", "T1021.001", "RDP logon from FIN-LT-07"),
    ("e07", "ENG-WS-11", "netconn", "files.cloudshare.example", "normal file sync"),
    ("e08", "HR-LT-02", "dns", "login.corpsso.example", "single sign-on"),
    ("e09", "POS-GW-01", "netconn", "198.51.100.23", "outbound HTTPS to unknown address"),
    ("e10", "POS-GW-01", "process", "T1562.001", "sensor service stop requested"),
    ("e11", "HR-LT-02", "file", "9f2c41d7a0b35e6c8d1f4a7b2e9c0d35", "invoice_q4.docm saved from email"),
    ("e12", "ENG-WS-11", "process", "T1490", "vssadmin delete shadows /all /quiet"),
]

SAMPLES = {
    "Invoice lure loader (retail)": """Actor COPPER MARLIN targets retail finance teams with a phishing email that carries a macro invoice attachment.
The attached file has hash 9f2c41d7a0b35e6c8d1f4a7b2e9c0d35.
Opening it starts an encoded PowerShell script that fetches a second stage from hxxps://cdn-update-sync[.]example/s2.
The implant then beacons over HTTPS to 203[.]0[.]113[.]44.
Persistence is a scheduled task that runs at logon.
The operators dump LSASS memory and move laterally over Remote Desktop.
Victims should not block files[.]cloudshare[.]example, which the lure imitates but which is a legitimate service.
No ransomware has been observed in this campaign.""",
    "Store gateway intrusion (SaaS payments)": """A new cluster exploits a vulnerability in an internet-facing server used by payment gateways.
After access the operators disable the EDR sensor and antivirus.
Traffic from the implant goes to 198[.]51[.]100[.]23.
We found no evidence of password spraying or phishing.""",
    "Ransomware prelude (healthcare)": """Affiliates delete shadow copies with vssadmin before they encrypt files and drop a ransom note.
Stolen records are uploaded to cloud storage with rclone first.
Initial access is password spraying against accounts without MFA.""",
}


def _case(text, techniques, iocs=()):
    return {"text": text, "techniques": set(techniques), "iocs": set(iocs)}


LABELLED = [
    _case(SAMPLES["Invoice lure loader (retail)"], ["T1566.001", "T1059.001", "T1071.001", "T1053.005", "T1003.001", "T1021.001"],
          ["9f2c41d7a0b35e6c8d1f4a7b2e9c0d35", "cdn-update-sync.example", "203.0.113.44"]),
    _case(SAMPLES["Store gateway intrusion (SaaS payments)"], ["T1190", "T1562.001", "T1071.001"], ["198.51.100.23"]),
    _case(SAMPLES["Ransomware prelude (healthcare)"], ["T1490", "T1486", "T1567.002", "T1110.003"]),
    _case("Attackers run base64 PowerShell from a macro. Callbacks go to update-cache[.]example.", ["T1059.001", "T1071.001"], ["update-cache.example"]),
    _case("The group sprays common passwords across many accounts, then logs in over RDP.", ["T1110.003", "T1021.001"]),
    _case("Operators were exploiting the web server and planting a webshell. They did not encrypt anything.", ["T1190"]),
    _case("Credentials are harvested by minidumping the LSASS process with comsvcs.", ["T1003.001"]),
    _case("Exfiltrating archives by uploading them to a storage bucket with rclone to 192[.]0[.]2[.]17.", ["T1567.002"], ["192.0.2.17"]),
    _case("The loader tampers with Defender, then schedules tasks for persistence.", ["T1562.001", "T1053.005"]),
    _case("Ransomware crews encrypt hypervisors and delete backups.", ["T1486", "T1490"]),
    _case("This bulletin reports that no lateral movement over remote desktop was seen. The only activity was a phishing attachment.", ["T1566.001"]),
    _case("Our vendor patched the exploit last week; customers need not take action on the server.", []),
]
