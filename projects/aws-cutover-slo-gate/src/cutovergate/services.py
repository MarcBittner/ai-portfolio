"""Invented services of a healthcare decision-support platform part way through a move to AWS."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Fault:
    key: str
    fix_label: str
    what_happened: str
    cause: str
    actions: tuple[str, ...]


@dataclass(frozen=True)
class Service:
    key: str
    name: str
    used_by: str
    rpm: int
    availability_slo: float
    latency_ms: int
    latency_slo: float
    budget_used_before: float
    base_error: float
    base_ms: float
    fault: Fault | None = None


SERVICES = {
    s.key: s
    for s in (
        Service(
            "evidence-search",
            "Clinical evidence search",
            "Clinicians comparing devices before a purchase",
            1800, 0.999, 500, 0.99, 0.31, 0.0002, 180,
            Fault(
                "chatty-db",
                "Add an RDS read replica in AWS",
                "Searches served from AWS became slow while searches served on-premises stayed normal.",
                "The new AWS service still read the on-premises database, one query per search result. "
                "Each query crossed the site link, so the delay was multiplied by the number of results.",
                (
                    "Put a read replica next to the service and point reads at it (infrastructure as code).",
                    "Add a latency check for cross-site calls to the cutover gate.",
                    "Batch the per-result lookups into one query.",
                ),
            ),
        ),
        Service(
            "safety-alert-feed",
            "Device safety alert feed",
            "Hospital safety officers waiting on recall notices",
            900, 0.999, 800, 0.99, 0.22, 0.0003, 240,
            Fault(
                "subnet-egress",
                "Allow the second subnet through to the mail relay",
                "About half of the alert deliveries sent from AWS failed. On-premises delivery was unaffected.",
                "The firewall rule for the on-premises mail relay listed only one of the two AWS subnets. "
                "Tasks placed in the other subnet timed out on every send.",
                (
                    "Generate the relay allow list from the subnet definitions in Terraform.",
                    "Add a connectivity test per subnet to the deploy pipeline.",
                    "Queue failed sends and retry, so a network fault delays an alert instead of losing it.",
                ),
            ),
        ),
        Service(
            "price-benchmark-api",
            "Supply price benchmark API",
            "Supply chain teams checking a quote",
            1200, 0.999, 600, 0.99, 0.18, 0.0002, 210,
        ),
        Service(
            "report-export",
            "Member report export",
            "Analysts downloading quarterly reports",
            60, 0.995, 3000, 0.95, 0.40, 0.001, 900,
        ),
    )
}

STEPS = (5, 25, 50, 100)
