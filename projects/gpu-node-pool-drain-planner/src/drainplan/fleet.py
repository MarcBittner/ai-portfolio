from __future__ import annotations

from dataclasses import dataclass, field

DRIVER_PIN = "570.133"
KERNEL_PIN = "6.8.0"

GPU = {
    "rtx5090": {"vram": 32, "label": "RTX 5090 (consumer)"},
    "a100-40": {"vram": 40, "label": "A100 40GB"},
    "h100-80": {"vram": 80, "label": "H100 80GB"},
}


@dataclass
class Node:
    id: str
    region: str
    site: str
    capacity: str
    gpu: str
    gpus: int
    price: float
    runtime: str = "k3s"
    driver: str = DRIVER_PIN
    kernel: str = KERNEL_PIN
    rebar: bool = True
    p2p: bool = True
    numa_nodes: int = 1
    disk_pct: int = 40
    state: str = "ready"
    used: int = 0
    pods: list[str] = field(default_factory=list)

    @property
    def vram(self) -> int:
        return GPU[self.gpu]["vram"]

    @property
    def free(self) -> int:
        return self.gpus - self.used if self.state == "ready" else 0

    def public(self) -> dict:
        return {
            "id": self.id, "region": self.region, "site": self.site, "capacity": self.capacity,
            "gpu": GPU[self.gpu]["label"], "gpus": self.gpus, "vram_gb": self.vram, "price_per_gpu_hr": self.price,
            "runtime": self.runtime, "driver": self.driver, "kernel": self.kernel, "rebar": self.rebar,
            "p2p": self.p2p, "numa_nodes": self.numa_nodes, "disk_pct": self.disk_pct, "state": self.state,
            "used": self.used, "pods": list(self.pods),
        }


@dataclass(frozen=True)
class Workload:
    id: str
    replicas: int
    gpus_per_replica: int
    min_vram: int
    priority: int
    spot_ok: bool
    regions: tuple[str, ...]
    note: str


def build_fleet() -> list[Node]:
    nodes: list[Node] = []
    for i in range(1, 7):
        nodes.append(Node(f"sfo-rack-{i:02d}", "us-west", "on-prem SFO (EPYC SP5)", "on-prem", "rtx5090", 4, 0.31, numa_nodes=2))
    for i in range(1, 5):
        nodes.append(Node(f"dal-rack-{i:02d}", "us-central", "on-prem DAL (EPYC SP5)", "on-prem", "rtx5090", 4, 0.34, numa_nodes=2))
    for i in range(1, 4):
        nodes.append(Node(f"cloud-a-h100-{i:02d}", "us-east", "cloud A", "on-demand", "h100-80", 8, 4.10, runtime="k8s"))
    for i in range(1, 6):
        nodes.append(Node(f"cloud-a-a100-spot-{i:02d}", "us-east", "cloud A", "spot", "a100-40", 8, 1.15, runtime="k8s"))
    for i in range(1, 5):
        nodes.append(Node(f"cloud-b-a100-spot-{i:02d}", "eu-west", "cloud B", "spot", "a100-40", 8, 1.05, runtime="k8s"))
    by = {n.id: n for n in nodes}
    by["sfo-rack-03"].rebar = False
    by["sfo-rack-05"].p2p = False
    by["dal-rack-02"].driver = "550.120"
    by["dal-rack-04"].disk_pct = 94
    by["sfo-rack-06"].kernel = "5.15.0"
    by["dal-rack-03"].kernel = "5.15.0"
    return nodes


def workloads() -> list[Workload]:
    w = Workload
    return [
        w("chat-70b", 3, 2, 80, 10, False, ("us-east", "us-west", "us-central"), "70B chat model, tensor-parallel over 2 GPUs, needs 80 GB cards"),
        w("chat-8b", 8, 1, 24, 9, False, ("us-west", "us-central", "us-east"), "8B chat model, latency-sensitive, never on spot"),
        w("coder-32b", 2, 2, 32, 8, False, ("us-west", "us-central"), "32B code model, two GPUs per replica"),
        w("sdxl-render", 6, 1, 24, 6, True, ("us-west", "us-central", "us-east", "eu-west"), "image generation, retryable"),
        w("whisper-asr", 6, 1, 16, 5, True, ("us-west", "us-central", "us-east", "eu-west"), "speech to text"),
        w("embed-bge", 10, 1, 8, 4, True, ("us-west", "us-central", "us-east", "eu-west"), "embedding service, stateless"),
        w("rerank", 4, 1, 16, 7, True, ("eu-west",), "reranker pinned to EU for data residency"),
        w("batch-captions", 56, 1, 24, 2, True, ("us-west", "us-central", "us-east", "eu-west"), "overnight batch, fills what is left"),
    ]
