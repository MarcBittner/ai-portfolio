from __future__ import annotations

from dataclasses import dataclass

REGIONS = {
    "gcp": {"us-central1": "usc1", "europe-west4": "euw4", "asia-southeast1": "ase1"},
    "aws": {"us-east-1": "use1", "eu-west-1": "euw1", "ap-southeast-2": "apse2"},
}
ENVS = {"dev": 1, "staging": 1, "prod": 4}


@dataclass(frozen=True)
class Cluster:
    name: str
    cloud: str
    region: str
    env: str
    nodes: int


def clusters() -> list[Cluster]:
    out = []
    for cloud, regions in REGIONS.items():
        for region, short in regions.items():
            for env, count in ENVS.items():
                for i in range(1, count + 1):
                    nodes = {"dev": 6, "staging": 9, "prod": 18 + 4 * i}[env]
                    out.append(Cluster(f"{cloud}-{short}-{env}-{i}", cloud, region, env, nodes))
    return out


# Samples in one scrape of the job's largest target: (fixed, per cluster node).
SAMPLES = {
    "kube-state-metrics": (4000, 600),
    "node-exporter": (900, 0),
    "vm-proxy": (1800, 0),
    "cilium-agent": (1200, 0),
    "coredns": (2500, 0),
    "ingress-nginx": (12000, 300),
    "cert-manager": (400, 0),
    "apiserver": (30000, 200),
}


def samples(job: str, cluster: Cluster) -> int:
    fixed, per_node = SAMPLES[job]
    return fixed + per_node * cluster.nodes
