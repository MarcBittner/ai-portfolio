"""Invented fleet: six object-storage clusters, five weeks of daily figures, incidents and open vulnerabilities."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

AS_OF = date(2026, 12, 21)
DAYS = 35


@dataclass(frozen=True)
class Cluster:
    name: str
    sla: float
    hosts: int
    min_serving: int
    unhealthy: int
    owner: str


CLUSTERS = [
    Cluster("us-west-001", 99.9, 48, 40, 0, "Storage Platform"),
    Cluster("us-west-002", 99.9, 64, 54, 0, "Storage Platform"),
    Cluster("us-west-004", 99.95, 40, 36, 1, "API and Load Balancing"),
    Cluster("us-east-005", 99.9, 56, 46, 0, "Storage Platform"),
    Cluster("eu-central-003", 99.95, 44, 38, 0, "API and Load Balancing"),
    Cluster("ca-east-006", 99.9, 32, 28, 0, "Data Center Operations"),
]

# metric: (label, unit, static page threshold, decimals)
METRICS = {
    "disk_used": ("Disk space used", "%", 85.0, 1),
    "put_p99_ms": ("Upload latency, slowest 1%", "ms", 800.0, 0),
    "drive_fail_week": ("Drive failures in 7 days", "drives", 14.0, 1),
    "rebuild_hours": ("Longest shard rebuild", "hours", 36.0, 1),
}

_BASE = {"disk_used": 66.0, "put_p99_ms": 420.0, "drive_fail_week": 6.0, "rebuild_hours": 17.0}
# (cluster, metric): (value today, change per day over the last two weeks)
_TRENDS = {
    ("eu-central-003", "put_p99_ms"): (662.0, 21.0),
    ("us-west-002", "disk_used"): (79.4, 0.21),
    ("us-east-005", "drive_fail_week"): (11.2, 0.42),
    ("us-east-005", "rebuild_hours"): (29.5, 0.9),
    ("us-west-004", "put_p99_ms"): (835.0, 6.0),
}
_WOBBLE = [0.0, 0.6, -0.4, 0.3, -0.7, 0.5, -0.3]


def series(cluster: str, metric: str) -> list[float]:
    i = [c.name for c in CLUSTERS].index(cluster)
    today, slope = _TRENDS.get((cluster, metric), (_BASE[metric] * (1 + (i - 2.5) * 0.025), 0.0))
    noise = _BASE[metric] * 0.004
    out = []
    for back in range(DAYS - 1, -1, -1):
        trend = today - slope * min(back, 14) - slope * 0.1 * max(back - 14, 0)
        out.append(round(trend + _WOBBLE[(back + i) % 7] * noise * (back > 0), 2))
    return out


@dataclass(frozen=True)
class Incident:
    id: str
    day: int
    cluster: str
    title: str
    cause: str
    impact_min: float


def _d(days_ago: int) -> int:
    return AS_OF.day - days_ago


INCIDENTS = [
    Incident("INC-2041", _d(19), "eu-central-003", "Uploads timing out after a load balancer failover", "IPVS connection table full", 14.0),
    Incident("INC-2047", _d(15), "us-west-004", "Elevated 503s on the S3-compatible API", "IPVS connection table full", 11.0),
    Incident("INC-2052", _d(12), "us-east-005", "Slow reads while three vaults rebuilt", "Drive batch failing early", 6.0),
    Incident("INC-2058", _d(8), "us-west-004", "Login and key creation errors", "Certificate renewal missed", 9.0),
    Incident("INC-2063", _d(5), "us-east-005", "Read errors during a rebuild backlog", "Drive batch failing early", 12.0),
    Incident("INC-2066", _d(2), "eu-central-003", "Upload errors at the evening peak", "IPVS connection table full", 5.0),
]

ACTIONS = {
    "IPVS connection table full": (
        "API and Load Balancing", 14,
        "Raise ip_vs conn_tab_bits in the host build, and alert on active connections above 70% of the tested limit",
        "Load test one director to the old failure level with no refused connections",
    ),
    "Drive batch failing early": (
        "Data Center Operations", 21,
        "Pull the remaining drives of the batch ahead of failure and open a case with the drive vendor",
        "Weekly failures in the cluster back under 8 for two weeks",
    ),
    "Certificate renewal missed": (
        "Security Engineering", 10,
        "Automate renewal and page 14 days before expiry",
        "A forced renewal in staging completes with no manual step",
    ),
}


@dataclass(frozen=True)
class Vuln:
    id: str
    title: str
    severity: str
    cluster: str
    hosts: int
    found: date


def _ago(n: int) -> date:
    return AS_OF - timedelta(days=n)


VULNS = [
    Vuln("VULN-311", "Kernel privilege escalation", "critical", "us-west-002", 26, _ago(3)),
    Vuln("VULN-311", "Kernel privilege escalation", "critical", "eu-central-003", 24, _ago(3)),
    Vuln("VULN-311", "Kernel privilege escalation", "critical", "us-west-004", 12, _ago(3)),
    Vuln("VULN-298", "OpenSSL memory corruption", "high", "us-east-005", 56, _ago(22)),
    Vuln("VULN-298", "OpenSSL memory corruption", "high", "us-west-001", 48, _ago(22)),
    Vuln("VULN-276", "Drive firmware update tool flaw", "medium", "ca-east-006", 32, _ago(40)),
]

DEADLINE_DAYS = {"critical": 7, "high": 30, "medium": 90}
