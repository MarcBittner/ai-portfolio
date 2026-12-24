"""The invented wave: a parcel carrier moving nine workloads to Google Cloud. Dates follow the calendar."""

from datetime import date, timedelta
from functools import cache
from pathlib import Path

EXPORTS = Path(__file__).parent / "exports"
STAGES = [
    {"export": "plan", "label": "Terraform plan", "day": 0},
    {"export": "state-wednesday", "label": "Wednesday's state", "day": 9},
    {"export": "state-friday", "label": "Friday's state", "day": 11},
]
CORE = "module.label_render."


@cache
def export_text(name: str) -> str:
    if name not in {s["export"] for s in STAGES}:
        raise KeyError(name)
    return (EXPORTS / f"{name}.json").read_text()


def register(today: date) -> dict:
    monday = today - timedelta(days=today.weekday())
    cutover = monday + timedelta(days=12)

    def on(offset: int) -> str:
        """Days before or after the cutover."""
        return (cutover + timedelta(days=offset)).isoformat()

    def workload(name: str, about: str, source: str, cost: int, *needs: str) -> dict:
        return {"name": name, "about": about, "source": source, "weekly_cost": cost, "needs": list(needs), "call": "auto"}

    def design(name: str, approved: int, conditions: list[tuple[str, str, str]], **extra: object) -> dict:
        return {"workload": name, "approved": on(approved), "conditions": [{"threat": t, "text": x, "rule": r} for t, x, r in conditions], **extra}

    return {
        "wave": "Wave 3",
        "as_of": monday.isoformat(),
        "cutover": cutover.isoformat(),
        "planned_cutover": cutover.isoformat(),
        "next_wave": on(28),
        "project_numbers": {"parcel-core-prod": "410000000101", "parcel-media-prod": "410000000102", "parcel-pay-prod": "410000000103", "parcel-edge-prod": "410000000104"},
        "onprem_ranges": ["10.20.0.0/16"],
        "max_exception_days": 90,
        "sla_days": {"known_exploited": 14, "critical": 30, "high": 60, "other": 90},
        "team": [
            {"discipline": "Cloud", "hours_per_week": 7},
            {"discipline": "Identity", "hours_per_week": 4},
            {"discipline": "Network", "hours_per_week": 5},
            {"discipline": "AppSec", "hours_per_week": 4},
            {"discipline": "Architecture", "hours_per_week": 3},
        ],
        "effort": {f"ING-ALL|{CORE}google_cloud_run_v2_service.render": 14},
        "workloads": [
            workload("address-book", "Recipient names, addresses and gate codes", "Data center", 4100),
            workload("tracking-api", "Public parcel tracking", "AWS", 3600, "address-book"),
            workload("label-render", "Draws the shipping label at the packing bench", "AWS", 2400),
            workload("claims-portal", "Damage claims with photo upload", "AWS", 1900, "proof-archive"),
            workload("proof-archive", "Signatures and doorstep photos", "Data center", 2800),
            workload("route-planner", "Plans the driver routes each night", "Data center", 5200),
            workload("edi-gateway", "Order files from large shippers over SFTP", "Data center", 7400),
            workload("driver-pay", "Stops, rates and weekly settlements", "Data center", 3300),
            workload("depot-scan-ingest", "Barcode scans from the depots", "AWS", 2900),
        ],
        "designs": [
            design(
                "address-book",
                -40,
                [
                    ("I", "Database has no public address and needs a client certificate", "SQL-OPEN"),
                    ("I", "Data stays inside the enforced perimeter", "PERIMETER"),
                    ("R", "Every read is logged for the SIEM", "AUDIT"),
                ],
                access=["address-book/recipients"],
            ),
            design(
                "tracking-api",
                -38,
                [
                    ("D", "Public only through the load balancer, with a rate limit", "ING-ALL"),
                    ("E", "No role on the whole project beyond the database client", "IAM-PROJECT"),
                    ("T", "Image pinned by digest", "IMG-TAG"),
                ],
                public=True,
                access=["address-book/recipients"],
            ),
            design(
                "label-render",
                -36,
                [
                    ("S", "Callers arrive through the load balancer", "ING-ALL"),
                    ("E", "Signs links as itself, never as another account", "IAM-PROJECT"),
                    ("I", "Reads label templates, no address data", "ACCESS"),
                ],
                public=True,
            ),
            design(
                "claims-portal",
                -30,
                [("T", "No exploited flaw in the image library that opens uploads", "VULN"), ("I", "Reads the proof archive only", "ACCESS")],
                public=True,
                access=["proof-archive/parcel-proof-archive"],
            ),
            design(
                "proof-archive", -30, [("I", "Bucket can never be made public", "BUCKET-PUBLIC"), ("I", "Perimeter enforced, not dry run", "PERIMETER"), ("I", "Encrypted with a key we hold", "KMS")]
            ),
            design("route-planner", -27, [("E", "Each pod has its own identity", "GKE-ID"), ("S", "Control plane has no public endpoint", "GKE-API")]),
            design(
                "edi-gateway",
                -33,
                [("S", "SFTP open to the shippers' ranges only", "FW-ADMIN"), ("E", "Reaches one file server in the data center", "SEGMENT")],
                onprem=["10.20.4.15/32"],
                partner_ranges=["198.51.100.0/24", "203.0.113.16/28"],
            ),
            design("depot-scan-ingest", -35, [("S", "Internal callers only", "ING-ALL"), ("T", "Image pinned by digest", "IMG-TAG")]),
        ],
        "exceptions": [
            {
                "id": "EX-104",
                "rule": "ING-ALL",
                "address": f"{CORE}google_cloud_run_v2_service.render",
                "reason": "Bench printers at 14 depots call the old address until they are reflashed",
                "owner": "Director, depot systems",
                "approved": on(-52),
                "expires": on(4),
                "withdrawn": False,
                "control": {"text": "at most 10 instances", "address": f"{CORE}google_cloud_run_v2_service.render", "field": "template.scaling.max_instance_count", "equals": 10},
            },
            {
                "id": "EX-117",
                "rule": "IAM-PROJECT",
                "address": f"{CORE}google_project_iam_member.signer[0]",
                "reason": "Service signs download links for finished labels",
                "owner": "Director, software engineering",
                "approved": on(-24),
                "expires": on(60),
                "withdrawn": False,
                "control": None,
            },
            {
                "id": "EX-109",
                "rule": "GKE-ID",
                "address": "module.route_planner.google_container_cluster.planner",
                "reason": "Solver library cannot fetch its own token yet",
                "owner": "Manager, network planning",
                "approved": on(-27),
                "expires": on(45),
                "withdrawn": False,
                "control": {"text": "network policy on Dataplane V2", "address": "module.route_planner.google_container_cluster.planner", "field": "datapath_provider", "equals": "ADVANCED_DATAPATH"},
            },
            {
                "id": "EX-112",
                "rule": "VM-IP",
                "address": "module.edi_gateway[0].google_compute_instance.gateway",
                "reason": "Shippers allow-list one fixed address",
                "owner": "Director, integrations",
                "approved": on(-33),
                "expires": on(50),
                "withdrawn": False,
                "control": None,
            },
            {
                "id": "EX-121",
                "rule": "PERIMETER",
                "address": "module.proof_archive.google_storage_bucket.proof",
                "reason": "Perimeter in dry run while real callers are listed",
                "owner": "Director, customer care",
                "approved": on(-60),
                "expires": on(-3),
                "withdrawn": False,
                "control": None,
            },
        ],
        "scans": [
            {"image": "address-sync@sha256:0f6c2d9b7e18a4355dd0c1f98e7b26a4493fbe1d5c80a7726e3b9d14f05c8a61", "flaws": []},
            {
                "image": "tracking-api@sha256:a91d4e7720bc83f5164de90a7c2bf8315d06ea94c7b1f2380e5da6497cb3f012",
                "flaws": [{"id": "CVE-2023-38545", "package": "curl", "cvss": 9.8, "known_exploited": False, "found": on(-20)}],
            },
            {"image": "label-render@sha256:c37e5a0192fd4b6887a1ce5b30d9f27416be8053da7c4f91e26b0d38a5f4719c", "flaws": []},
            {"image": "depot-scan-ingest@sha256:62e8b4f1d73a09c5ef21746b8a0dc935e7f4c1b2089a6d53174ecb08f29d5a3e", "flaws": []},
            {
                "image": "claims-portal@sha256:5b1f0c7e9a42d3868c1e7f20ab94d6153ee8c07fb2a96d41c3570e8b9f61d2a4",
                "flaws": [{"id": "CVE-2023-4863", "package": "libwebp", "cvss": 8.8, "known_exploited": True, "found": on(-13)}],
            },
            {"image": "claims-portal@sha256:d20c96ab37f1e85b4406c1f8a9e3527db1f04c68a7e2935bd84f61ce70a9b358", "flaws": []},
            {"image": "driver-pay@sha256:e40b97c1fa5d28630b7ec914ad8f35762c90eb18d4a37f05b6128ecd93f7a05b", "flaws": []},
        ],
        "agreed": [],
    }


def blank(today: date) -> dict:
    """The register a visitor's own export starts with: the same team and dates, and nothing approved yet."""
    kept = {"as_of", "cutover", "planned_cutover", "next_wave", "max_exception_days", "sla_days", "team"}
    return {k: v for k, v in register(today).items() if k in kept} | {
        "wave": "Your export",
        "project_numbers": {},
        "onprem_ranges": ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"],
        "effort": {},
        "workloads": [],
        "designs": [],
        "exceptions": [],
        "scans": [],
        "agreed": [],
    }
