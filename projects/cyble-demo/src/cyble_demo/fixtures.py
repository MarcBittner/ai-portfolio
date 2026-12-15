"""Synthetic seed data for acme-demo.example. Every name, host and breach is invented."""

from __future__ import annotations

from datetime import date

DOMAIN = "acme-demo.example"
AS_OF = date(2026, 12, 15)

# name, kind, tech, owner, monitored, cert_days_left, forgotten
_H = [
    ("www", "web", "nginx 1.25", "Web", True, 71, False),
    ("app", "web", "node 20", "Platform", True, 64, False),
    ("api", "api", "envoy", "Platform", True, 58, False),
    ("api-v2", "api", "envoy", "Platform", True, 9, False),
    ("auth", "identity", "keycloak 24", "Security", True, 80, False),
    ("sso", "identity", "keycloak 24", "Security", True, 80, False),
    ("admin", "internal-tool", "django 4.2", "Platform", True, 44, False),
    ("billing", "web", "node 20", "Payments", True, 51, False),
    ("status", "web", "statuspage", "SRE", True, 88, False),
    ("docs", "web", "docusaurus", "DevRel", True, 27, False),
    ("blog", "web", "wordpress 6.4", "Marketing", True, 60, False),
    ("cdn", "edge", "cloudfront", "Web", True, 90, False),
    ("assets", "edge", "cloudfront", "Web", True, 90, False),
    ("mail", "mail", "postfix 3.8", "IT", True, 14, False),
    ("mx1", "mail", "postfix 3.8", "IT", True, 75, False),
    ("vpn", "network", "openvpn 2.6", "IT", True, 21, False),
    ("grafana", "internal-tool", "grafana 10", "SRE", True, 47, False),
    ("jenkins", "internal-tool", "jenkins 2.426", "Platform", True, 52, False),
    ("git", "internal-tool", "gitea 1.21", "Platform", True, 66, False),
    ("wiki", "internal-tool", "confluence", "IT", True, 70, False),
    ("support", "web", "zendesk", "Support", True, 84, False),
    ("careers", "web", "greenhouse", "People", True, 77, False),
    ("partners", "web", "node 20", "Partnerships", True, 6, False),
    ("portal", "web", "node 20", "Platform", True, 62, False),
    ("sandbox-api", "api", "envoy", "Platform", True, 55, False),
    ("metrics", "internal-tool", "prometheus", "SRE", True, 49, False),
    ("files", "web", "minio", "Platform", True, 3, False),
    ("uploads", "api", "envoy", "Platform", True, 59, False),
    ("search", "api", "opensearch", "Platform", True, 68, False),
    ("ws", "api", "envoy", "Platform", True, 63, False),
    ("webhooks", "api", "envoy", "Payments", True, 72, False),
    ("legacy-crm", "web", "php 7.4", "Sales Ops", False, 40, False),
    ("demo", "web", "node 20", "Sales Eng", False, 33, False),
    ("events", "web", "node 18", "Marketing", False, 58, False),
    ("status-eu", "web", "statuspage", "SRE", True, 88, False),
    ("eu-app", "web", "node 20", "Platform", True, 64, False),
    ("eu-api", "api", "envoy", "Platform", True, 58, False),
    ("staging-old", "staging", "apache 2.4.41", None, False, 120, True),
    ("staging-payments-2023", "staging", "node 16", None, False, 90, True),
    ("staging-mobile-api", "staging", "envoy", None, False, 85, True),
]

_FIRST_SEEN = {"staging-old": "2023-02-11", "staging-payments-2023": "2023-06-02", "staging-mobile-api": "2024-01-19"}

# id, host, severity, theme, title, control, effort_days, first_seen, linked_accounts
_F = [
    ("F-01", "staging-payments-2023", "critical", "Forgotten staging", "Payments sandbox answers on the public internet with a default admin login", "CC6.6", 1, "2026-10-02", ()),
    ("F-02", "staging-old", "critical", "Forgotten staging", "Version-control metadata directory readable over HTTP, leaking source and keys", "CC6.1", 1, "2026-11-04", ()),
    ("F-03", "admin", "critical", "Access paths", "Admin console reachable from any address; no IP allowlist in front of the login", "CC6.1", 3, "2026-09-21", ()),
    ("F-04", "auth", "critical", "Credential hygiene", "Plaintext passwords for 3 admin-role accounts present in synthetic breach #12", "CC6.2", 2, "2026-11-20", ("admin",)),
    ("F-05", "files", "critical", "Certificate lifecycle", "Certificate expires in 3 days and has no automated renewal", "CC6.7", 2, "2026-12-01", ()),
    ("F-06", "staging-mobile-api", "high", "Forgotten staging", "Verbose stack traces and internal hostnames in error responses", "CC7.1", 1, "2026-10-15", ()),
    ("F-07", "partners", "high", "Certificate lifecycle", "Certificate expires in 6 days; renewal is a manual ticket", "CC6.7", 1, "2026-12-03", ()),
    ("F-08", "auth", "high", "Credential hygiene", "9 breached accounts have no enforced second factor", "CC6.1", 4, "2026-11-20", ("all",)),
    ("F-09", "jenkins", "high", "Access paths", "Build server login page public; version disclosed", "CC6.6", 2, "2026-10-28", ()),
    ("F-10", "mail", "medium", "Email posture", "SPF is soft-fail and DMARC is monitor-only", "CC6.7", 1, "2026-08-14", ()),
    ("F-11", "legacy-crm", "medium", "Unmonitored hosts", "End-of-life PHP runtime, no monitoring, no owner of record for patches", "CC7.1", 5, "2026-07-30", ()),
    ("F-12", "api-v2", "medium", "Certificate lifecycle", "Certificate expires in 9 days", "CC6.7", 1, "2026-12-06", ()),
    ("F-13", "grafana", "medium", "Access paths", "Dashboards readable without login on a legacy path", "CC6.1", 1, "2026-09-09", ()),
    ("F-14", "mail", "medium", "Certificate lifecycle", "Certificate expires in 14 days", "CC6.7", 1, "2026-12-01", ()),
    ("F-15", "events", "medium", "Unmonitored hosts", "Marketing microsite on an old Node runtime outside monitoring", "CC7.2", 2, "2026-08-02", ()),
]

WEIGHTS = {"critical": 1.5, "high": 0.75, "medium": 0.25}

# account, role, hits: (exposed, source breach, first_seen)
_ACCOUNTS = [
    ("priya.nair", "admin", [("plaintext password", 12, "2026-11-20"), ("bcrypt hash", 12, "2026-11-20"), ("session token", 19, "2026-12-02")]),
    ("tomas.weber", "admin", [("plaintext password", 12, "2026-11-20"), ("bcrypt hash", 7, "2026-09-03")]),
    ("hana.sato", "admin", [("plaintext password", 12, "2026-11-21"), ("api key", 19, "2026-12-02")]),
    ("lena.okafor", "engineer", [("bcrypt hash", 12, "2026-11-20"), ("bcrypt hash", 7, "2026-09-03")]),
    ("dmitri.vasquez", "engineer", [("session token", 19, "2026-12-02")]),
    ("owen.mbeki", "support", [("plaintext password", 12, "2026-11-22")]),
    ("carla.rinaldi", "finance", [("bcrypt hash", 12, "2026-11-20")]),
    ("sam.adeyemi", "engineer", [("bcrypt hash", 7, "2026-09-03")]),
    ("ines.laurent", "sales", [("plaintext password", 12, "2026-11-23")]),
]

SCORE_HISTORY = [71, 73, 72, 76, 78, 77, 81, 83, 84, 86, 87]
CLOSED_DAYS = [4, 6, 9, 11, 14, 8, 19, 7, 12, 10, 5, 16]

SOC2 = {
    "CC6.1": "Logical access security",
    "CC6.2": "Credential issuance and removal",
    "CC6.6": "Boundary protection",
    "CC6.7": "Transmission protection",
    "CC7.1": "Vulnerability detection",
    "CC7.2": "Monitoring for anomalies",
}


def mask_email(account: str) -> str:
    first, last = account.split(".")
    return f"{first[0]}***.{last[0]}***@{DOMAIN}"


def hosts() -> list[dict]:
    out = []
    for name, kind, tech, owner, monitored, days, forgotten in _H:
        out.append({
            "host": f"{name}.{DOMAIN}", "name": name, "kind": kind, "tech": tech, "owner": owner,
            "monitored": monitored, "cert_days_left": days, "forgotten": forgotten,
            "first_seen": _FIRST_SEEN.get(name, "2022-05-01"),
        })
    return out


def findings() -> list[dict]:
    return [{
        "id": i, "host": f"{h}.{DOMAIN}", "severity": sev, "theme": theme, "title": title, "control": ctl,
        "control_name": SOC2[ctl], "effort_days": eff, "first_seen": fs, "linked_accounts": list(linked),
        "status": "open", "closed_after_days": None,
    } for i, h, sev, theme, title, ctl, eff, fs, linked in _F]


def credentials() -> list[dict]:
    out, n = [], 0
    for account, role, hits in _ACCOUNTS:
        for exposed, breach, seen in hits:
            n += 1
            out.append({
                "id": f"C-{n:02d}", "account": account, "masked": mask_email(account), "role": role,
                "exposed": exposed, "source": f"synthetic breach #{breach}", "first_seen": seen, "reset": False,
            })
    return out
