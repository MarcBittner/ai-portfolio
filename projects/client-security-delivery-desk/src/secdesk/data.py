"""Invented institutions, team and findings. Dates are relative to today so the week always reads as current."""
from datetime import date, timedelta


def seed(today: date | None = None) -> dict:
    t = today or date.today()

    def d(n: int) -> str:
        return (t + timedelta(days=n)).isoformat()

    team = [
        {"name": "Priya Nair", "role": "CISO", "hours": 150},
        {"name": "Devon Ellis", "role": "CISO", "hours": 140},
        {"name": "Sam Ortiz", "role": "Security analyst", "hours": 160},
        {"name": "Lena Park", "role": "Security analyst", "hours": 160},
    ]
    institutions = [
        {"id": "riverbend", "name": "Riverbend College", "ciso": "Priya Nair", "hours": 120, "planned": 112,
         "services": ["CISO services", "Vulnerability management", "Incident response"]},
        {"id": "northfield", "name": "Northfield Community College", "ciso": "Priya Nair", "hours": 60, "planned": 34,
         "services": ["CISO services", "Risk assessment"]},
        {"id": "lakeshore", "name": "Lakeshore State University", "ciso": "Devon Ellis", "hours": 200, "planned": 171,
         "services": ["CISO services", "Vulnerability management", "Penetration testing oversight",
                      "Incident response", "Security tool implementation"]},
        {"id": "mesa", "name": "Mesa Valley Technical Institute", "ciso": "Devon Ellis", "hours": 80, "planned": 52,
         "services": ["Vulnerability management", "Security tool implementation"]},
    ]

    def finding(fid, inst, title, sev, source, status, owner, due, **extra):
        return {"id": fid, "institution": inst, "title": title, "severity": sev, "source": source,
                "status": status, "owner": owner, "due": d(due), "fixed_by": "", "evidence": "",
                "exception": None, **extra}

    findings = [
        finding("RB-101", "riverbend", "Student information system admin console reachable from the internet",
                "Critical", "Penetration test", "Open", "", -3),
        finding("RB-102", "riverbend", "Multi-factor sign-in missing on 14 staff VPN accounts", "High",
                "Risk assessment", "Ready to validate", "College network team", 4, fixed_by="Sam Ortiz"),
        finding("RB-103", "riverbend", "Library servers missing two months of patches", "Medium", "Vulnerability scan",
                "Assigned", "College server team", 21),
        finding("NF-201", "northfield", "No tested restore of the finance system backup", "High", "Risk assessment",
                "Assigned", "College IT director", -9),
        finding("LS-301", "lakeshore", "Research file share open to every campus account", "High",
                "Penetration test", "Assigned", "Research computing", 6),
        finding("LS-302", "lakeshore", "Firewall logs not reaching the monitoring service", "High",
                "Tool onboarding", "Open", "", 2),
        finding("LS-303", "lakeshore", "Old TLS versions on the alumni portal", "Low", "Vulnerability scan",
                "Closed", "Web team", -20, fixed_by="Web team",
                evidence="Rescan shows only TLS 1.2 and 1.3 offered"),
        finding("MV-401", "mesa", "Shared local administrator password on lab computers", "Medium",
                "Vulnerability scan", "Assigned", "College help desk", 12),
    ]
    incidents = [
        {"id": "INC-12", "institution": "lakeshore", "title": "Phishing led to a mailbox forwarding rule",
         "lead": "Lena Park", "escalation": "Registrar and college legal contact", "update_due": d(-1),
         "updates": ["Mailbox contained, forwarding rule removed. Checking which messages left."]},
    ]
    return {"team": team, "institutions": institutions, "findings": findings, "incidents": incidents,
            "requests": []}
