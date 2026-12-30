"""Invented data: an engineering SaaS on AWS, sold to customers in regulated industries."""
from datetime import date

TODAY = date(2026, 12, 15)
PERIOD = (date(2026, 7, 1), date(2026, 12, 31))
OWNERS = ["SRE lead", "IT lead", "Application security engineer", "Platform engineer"]
FIX_DAYS = {"critical": 15, "high": 30, "medium": 90}

MONTHS = [date(2026, m, 5) for m in range(7, 13)]
QUARTERS = [date(2026, 7, 15), date(2026, 10, 15)]


def _monthly(prefix, late=(), missing=(), failed=()):
    out = []
    for due in MONTHS:
        m = due.month
        got = None if m in missing or due > TODAY else date(2026, m, 19 if m in late else 3)
        out.append({"due": due, "collected": got, "passed": m not in failed, "ref": f"{prefix}-2026-{m:02d}" if got else ""})
    return out


def _quarterly(prefix, late=(), missing=()):
    out = []
    for n, due in enumerate(QUARTERS, start=3):
        got = None if n in missing else date(2026, due.month, 28 if n in late else 12)
        out.append({"due": due, "collected": got, "passed": True, "ref": f"{prefix}-2026-Q{n}" if got else ""})
    return out


def _c(cid, name, area, criterion, question, claim, team, samples):
    return {"id": cid, "name": name, "area": area, "criterion": criterion, "question": question, "claim": claim,
            "team": team, "samples": samples}


def controls():
    return [
        _c("IAM-1", "Quarterly review of privileged AWS access", "AWS", "CC6.3", "Who can reach production, and how often is that checked?",
           "Privileged access to production is reviewed every quarter and unused access is removed.", "SRE lead", _quarterly("IAM1", late=(4,))),
        _c("IAM-2", "Multi-factor sign-in on every admin role", "Corporate", "CC6.1", "Is multi-factor authentication enforced for administrators?",
           "Every administrative role requires multi-factor sign-in, checked monthly.", "IT lead", _monthly("IAM2")),
        _c("LOG-1", "CloudTrail to a locked log bucket", "AWS", "CC7.2", "Are administrative actions logged so they cannot be altered?",
           "All AWS administrative actions are logged to storage that cannot be changed, checked monthly.", "Platform engineer", _monthly("LOG1")),
        _c("ENC-1", "Encryption at rest on databases and buckets", "AWS", "CC6.1", "Is customer data encrypted at rest?",
           "Customer data stores are encrypted at rest, checked monthly.", "Platform engineer", _monthly("ENC1", failed=(9,))),
        _c("SEC-1", "Rotation of service secrets", "AWS", "CC6.1", "How are service credentials managed and rotated?",
           "Service credentials live in a secrets manager and are rotated every quarter.", "Platform engineer", _quarterly("SEC1", missing=(4,))),
        _c("EDR-1", "Endpoint protection on company laptops", "Corporate", "CC6.8", "Are employee devices protected against malware?",
           "Every company laptop runs endpoint protection, with coverage checked monthly.", "IT lead", _monthly("EDR1")),
        _c("SDL-1", "Pipeline security checks block a merge", "Product", "CC8.1", "Is code checked for security flaws before release?",
           "Changes cannot merge while security checks fail.", "Application security engineer", _monthly("SDL1")),
        _c("BCK-1", "Database restore test", "AWS", "A1.3", "Have you shown that backups can be restored?",
           "A database restore is tested every quarter.", "SRE lead", _quarterly("BCK1")),
    ]


def _v(vid, title, severity, found, internet, customer_data, owner):
    return {"id": vid, "title": title, "severity": severity, "found": found, "internet": internet,
            "customer_data": customer_data, "owner": owner, "fixed": False}


def vulns():
    return [
        _v("V-31", "File import parser allows server-side request forgery", "high", date(2026, 10, 20), True, True, ""),
        _v("V-32", "Outdated TLS library on the public load balancer", "critical", date(2026, 11, 20), True, False, "SRE lead"),
        _v("V-33", "Critical library flaw in an internal build tool", "critical", date(2026, 12, 8), False, False, "Platform engineer"),
        _v("V-34", "Cross-project read through the export API", "high", date(2026, 11, 2), True, True, "Application security engineer"),
        _v("V-35", "Verbose errors name internal hosts", "medium", date(2026, 10, 1), True, False, ""),
        _v("V-36", "Old admin account on a test database", "medium", date(2026, 8, 30), False, True, "IT lead"),
    ]


VENDORS = [
    {"name": "Managed detection and response", "cost": 96000, "renews": date(2027, 2, 1), "promised": "critical alerts answered in 30 min",
     "measured": "median 55 min over 11 alerts", "met": False},
    {"name": "Endpoint protection", "cost": 28000, "renews": date(2027, 6, 30), "promised": "100% of company laptops",
     "measured": "212 of 214 laptops", "met": False},
    {"name": "Penetration testing", "cost": 42000, "renews": date(2027, 4, 15), "promised": "report within 10 business days",
     "measured": "delivered in 8", "met": True},
    {"name": "Vulnerability scanner", "cost": 35000, "renews": date(2027, 1, 20), "promised": "daily scan of every AWS account",
     "measured": "daily, all 6 accounts", "met": True},
]
