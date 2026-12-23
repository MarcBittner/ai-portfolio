"""Services and their monitors. The simulator, the Terraform file and the screen all read this."""

ENVS = ("dev", "test", "prod")
RESTORE_TEST_MAX_DAYS = 30

SERVICES = {
    "checkout-payments": {
        "what": "Takes card payments for session minutes",
        "runs_on": "Amazon Linux on EC2",
        "live": "4.7.2",
        "candidate": "4.8.0",
        "fixed": "4.8.1",
        "errors_max": 2.0,
        "latency_max": 800,
        "hosts_min": 4,
        "fault": "pool",
        "tested": True,
    },
    "advisor-availability": {
        "what": "Shows which advisors are online now",
        "runs_on": "Amazon Linux on EC2",
        "live": "2.2.0",
        "candidate": "2.3.0",
        "errors_max": 1.0,
        "latency_max": 400,
        "hosts_min": 3,
        "fault": "agent",
    },
    "call-routing": {
        "what": "Connects a caller to the chosen advisor",
        "runs_on": "Windows Server, SQL Server",
        "live": "7.0.4",
        "candidate": "7.1.0",
        "errors_max": 0.5,
        "latency_max": 600,
        "hosts_min": 2,
        "fault": "restore",
        "tested": True,
        "restore_days": 47,
    },
    "account-web": {
        "what": "Sign-in, profile and session history",
        "runs_on": "Windows Server, IIS",
        "live": "5.1.3",
        "candidate": "5.2.0",
        "errors_max": 1.5,
        "latency_max": 900,
        "hosts_min": 2,
        "tested": True,
    },
}

MONITORS = (
    ("errors", "Failed requests", "%"),
    ("latency", "p95 response time", "ms"),
    ("hosts", "Healthy hosts", ""),
)


def threshold(service: str, key: str) -> float:
    return SERVICES[service][{"errors": "errors_max", "latency": "latency_max", "hosts": "hosts_min"}[key]]


def breaches(key: str, value: float, limit: float) -> bool:
    return value < limit if key == "hosts" else value > limit
