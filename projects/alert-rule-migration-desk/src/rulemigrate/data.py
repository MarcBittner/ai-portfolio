"""Synthetic rule export from an old alerting platform, and one day of alert history."""

from __future__ import annotations

# Old platform semantics: text matching ignores case, `like` is a glob over the whole value.
LEGACY_RULES = [
    {
        "id": "R1",
        "name": "Database host saturation",
        "wave": 1,
        "owner": "Platform DBA lead",
        "filter": ["source = prometheus", "host like db-*", "severity in (critical, major)"],
        "extract": None,
        "group_by": ["host"],
        "window_min": 15,
        "playbook": "db-saturation",
    },
    {
        "id": "R2",
        "name": "Build pipeline failures",
        "wave": 1,
        "owner": "CI platform on-call",
        "filter": ["source = jenkins", "summary matches /build failed/"],
        "extract": {"field": "summary", "pattern": r"job (?P<job>[\w\-./]+)"},
        "group_by": ["job"],
        "window_min": 30,
        "playbook": "ci-broken-build",
    },
    {
        "id": "R3",
        "name": "Checkout latency",
        "wave": 1,
        "owner": "Payments SRE",
        "filter": ["source = dynatrace", "service in (checkout, payments)", "summary matches /latency|response time/"],
        "extract": None,
        "group_by": ["service"],
        "window_min": 10,
        "playbook": "checkout-latency",
    },
    {
        "id": "R4",
        "name": "Backup job emails",
        "wave": 2,
        "owner": "Storage team",
        "filter": ["source = email", "summary matches /backup (failed|incomplete)/"],
        "extract": {"field": "summary", "pattern": r"on (?P<target>[a-z0-9][a-z0-9\-.]*)"},
        "group_by": ["target"],
        "window_min": 120,
        "playbook": "backup-retry",
    },
    {
        "id": "R5",
        "name": "Certificate expiry",
        "wave": 2,
        "owner": "Security operations",
        "filter": ["summary matches /certificate .* expires/"],
        "extract": {"field": "summary", "pattern": r"certificate (?P<domain>\S+)"},
        "group_by": ["domain"],
        "window_min": 240,
        "playbook": "renew-certificate",
    },
]

# (minute of day, source, host, service, severity, summary)
_RAW = [
    (3, "prometheus", "db-orders-01", "orders", "critical", "CPU above 95% for 10m"),
    (5, "prometheus", "db-orders-01", "orders", "major", "Connection pool exhausted"),
    (9, "prometheus", "DB-ORDERS-02", "orders", "critical", "Replication lag 480s"),
    (11, "prometheus", "db-users-01", "users", "major", "Disk latency high"),
    (12, "prometheus", "rdb-cache-01", "sessions", "major", "Memory above 90%"),
    (14, "prometheus", "rdb-cache-02", "sessions", "critical", "Evictions spiking"),
    (16, "prometheus", "db-orders-01", "orders", "warning", "CPU above 80%"),
    (41, "prometheus", "db-orders-01", "orders", "critical", "CPU above 95% for 10m"),
    (60, "jenkins", "ci-1", "ci", "major", "Build FAILED: job payments/api-deploy #881"),
    (66, "jenkins", "ci-1", "ci", "major", "build failed: job payments/api-deploy #882"),
    (71, "jenkins", "ci-2", "ci", "major", "BUILD FAILED: job web.storefront #144"),
    (75, "jenkins", "ci-2", "ci", "minor", "Build Failed: job web.checkout #52"),
    (80, "jenkins", "ci-1", "ci", "info", "Build succeeded: job payments/api-deploy #883"),
    (88, "jenkins", "ci-1", "ci", "major", "build failed: job search/indexer #17"),
    (130, "dynatrace", "edge-3", "checkout", "major", "Response time degradation on /pay"),
    (133, "dynatrace", "edge-3", "payments", "major", "Latency p95 above 2s"),
    (136, "dynatrace", "edge-4", "checkout", "critical", "response time degradation on /cart"),
    (139, "dynatrace", "edge-4", "search", "major", "Latency p95 above 2s"),
    (150, "dynatrace", "edge-3", "checkout", "major", "Error rate 4%"),
    (200, "email", "mail-gw", "backup", "major", "Backup failed on nas-01.corp (exit 12)"),
    (215, "email", "mail-gw", "backup", "minor", "BACKUP INCOMPLETE on NAS-01.corp: 3 files skipped"),
    (230, "email", "mail-gw", "backup", "major", "Backup failed on Fileserver-7 (timeout)"),
    (236, "email", "mail-gw", "backup", "major", "backup failed on fileserver-9 (timeout)"),
    (260, "email", "mail-gw", "backup", "info", "Backup completed on nas-01.corp"),
    (300, "email", "mail-gw", "security", "major", "Certificate api.shop.example expires in 6 days"),
    (320, "prometheus", "edge-1", "edge", "major", "certificate api.shop.example expires in 6 days"),
    (350, "prometheus", "edge-2", "edge", "minor", "TLS Certificate pay.shop.example expires in 13 days"),
]

ALERTS = [
    {
        "id": f"A{i:02d}",
        "minute": m,
        "source": src,
        "host": host,
        "service": svc,
        "severity": sev,
        "summary": text,
    }
    for i, (m, src, host, svc, sev, text) in enumerate(_RAW, 1)
]
