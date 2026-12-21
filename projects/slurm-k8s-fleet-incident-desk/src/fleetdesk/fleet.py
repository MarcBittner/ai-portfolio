"""Synthetic fleet: one Slurm training cluster and one Kubernetes inference pool. No real system is touched."""
from dataclasses import dataclass, field


@dataclass
class Node:
    id: str
    scheduler: str
    partition: str
    gpus: int
    gpu_model: str
    state: str = "idle"
    reason: str = ""
    kernel: str = "6.8.0-48"
    driver: str = "560.35.03"
    jobs: list[str] = field(default_factory=list)

    @property
    def unavailable(self) -> bool:
        return self.state in {"drain", "drng", "down", "NotReady", "cordoned"}


def build_nodes() -> list[Node]:
    nodes = []
    for i in range(1, 9):
        nodes.append(Node(f"slurm-h100-{i:02d}", "slurm", "train-h100", 8, "H100 80GB", "alloc", jobs=["48213"]))
    for i in range(1, 5):
        nodes.append(Node(f"slurm-a100-{i:02d}", "slurm", "batch-a100", 8, "A100 40GB", "mix"))
    for i in range(1, 7):
        nodes.append(Node(f"k8s-a100-{i:02d}", "k8s", "serve-a100", 4, "A100 80GB", "Ready", jobs=["chat-70b", "embed-ranker"]))
    by = {n.id: n for n in nodes}
    for nid in ("slurm-h100-05", "slurm-h100-06", "slurm-h100-07"):
        by[nid].state, by[nid].reason, by[nid].jobs = "drain", "Kill task failed", []
    by["slurm-h100-03"].reason = "ib0 flapping"
    by["k8s-a100-04"].state, by["k8s-a100-04"].reason = "NotReady", "DiskPressure"
    for nid in ("slurm-h100-02", "slurm-h100-03", "k8s-a100-01", "k8s-a100-02", "k8s-a100-06"):
        by[nid].kernel = "6.8.0-31"
    return nodes


JOBS = {
    "48213": {"name": "train-base-34b", "gpus": 64, "partition": "train-h100", "checkpoint_min": 20, "state": "RUNNING"},
}
