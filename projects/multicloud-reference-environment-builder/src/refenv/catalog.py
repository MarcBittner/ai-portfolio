"""Static price and SLA table. Approximate list prices (730 h/month, US regions), a snapshot for a demo, not a quote."""

from __future__ import annotations

REGION = {"aws": "us-west-2", "gcp": "us-central1", "azure": "westus2"}
K8S = {"aws": "EKS", "gcp": "GKE", "azure": "AKS"}
CP_SLA = 0.9995
UNSUPPORTED_SLA = 0.995
DNS_FAILOVER = 0.9999
SINGLE_REPLICA = 0.995
SPREAD = 0.9999
MIN_NODES = 2

NODE = {
    2: {"aws": ("m6i.large", 70.08), "gcp": ("e2-standard-2", 48.91), "azure": ("Standard_D2s_v5", 70.08)},
    4: {"aws": ("m6i.xlarge", 140.16), "gcp": ("e2-standard-4", 97.82), "azure": ("Standard_D4s_v5", 140.16)},
    8: {"aws": ("m6i.2xlarge", 280.32), "gcp": ("e2-standard-8", 195.64), "azure": ("Standard_D8s_v5", 280.32)},
}
ALLOCATABLE = 0.8
GB_PER_VCPU = 4

CONTROL_PLANE = {"aws": 73.0, "gcp": 0.0, "azure_free": 0.0, "azure_standard": 73.0}
LOAD_BALANCER = {"aws": 22.0, "gcp": 18.25, "azure": 18.25}
NAT = {"aws": 32.85, "gcp": 2.0, "azure": 32.85}
STORAGE_GB = {"aws": 0.08, "gcp": 0.10, "azure": 0.075}
QUEUE = {"aws": 2.0, "gcp": 1.0, "azure": 10.0}
QUEUE_NAME = {"aws": "SQS", "gcp": "Pub/Sub", "azure": "Service Bus"}

NOTES = [
    "Prices are approximate list prices for a 730-hour month in one US region per cloud; load balancer, NAT and queue lines assume light traffic (about 5M messages a month).",
    "GKE shows no control-plane fee because one cluster per billing account is covered by the free credit.",
    "AKS Free tier has no uptime SLA; the builder switches to the Standard tier ($73) whenever the SLO is 99.9% or higher.",
]
