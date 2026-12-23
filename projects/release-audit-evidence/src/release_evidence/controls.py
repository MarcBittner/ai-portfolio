CONTROLS = {
    "access": ("CC6.1", "164.312(a)(1)", "Least-privilege access and secrets"),
    "network": ("CC6.6", "164.312(e)(1)", "Network boundary"),
    "encryption": ("CC6.7", "164.312(a)(2)(iv)", "Encryption of stored data"),
    "vulnerability": ("CC7.1", "164.308(a)(1)(ii)(B)", "Vulnerability remediation"),
    "logging": ("CC7.2", "164.312(b)", "Audit logging"),
    "change": ("CC8.1", "164.312(c)(1)", "Reviewed change before release"),
    "backup": ("A1.2", "164.308(a)(7)(ii)(A)", "Backups"),
    "risk": ("CC3.2", "164.308(a)(1)(ii)(A)", "Recorded risk decisions"),
}


def label(key: str) -> dict:
    soc2, hipaa, name = CONTROLS[key]
    return {"key": key, "soc2": soc2, "hipaa": hipaa, "name": name}
