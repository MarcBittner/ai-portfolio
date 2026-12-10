"""The scenario library: one record per capability a customer engineer needs to show."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    area: str
    hardware: str  # "virtual" or "gpu"
    ready_minutes: int
    hourly: float
    pain: str
    show: str
    outcome: str
    workload: str
    values: tuple[str, ...]  # config keys the scenario sets, checked against each release


SCENARIOS: dict[str, Scenario] = {
    s.id: s
    for s in [
        Scenario("shared-nodes", "Tenant clusters on shared nodes", "Tenant clusters", "virtual", 3, 0.40,
                 "Every team asks for its own cluster and the bill grows with each one.",
                 "Create two tenant clusters on one node pool, install conflicting CRDs in each, show neither sees the other.",
                 "One physical cluster serves many teams without them stepping on each other.",
                 "two nginx apps with different versions of the same CRD", ("sync.toHost.pods", "policies.resourceQuota")),
        Scenario("private-nodes", "Tenant clusters on private nodes", "Tenant clusters", "virtual", 7, 0.95,
                 "A regulated customer will not share a kernel with another tenant.",
                 "Join dedicated nodes to one tenant cluster and show that no other tenant can schedule on them.",
                 "Hard isolation for the customers who need it, from the same control plane.",
                 "a payments API pinned to dedicated nodes", ("privateNodes.enabled", "networking.podCIDR")),
        Scenario("auto-nodes", "Nodes that appear when a tenant needs them", "Auto nodes", "virtual", 6, 0.80,
                 "Idle nodes are paid for all night to cover the morning peak.",
                 "Scale a deployment from 2 to 40 pods, watch nodes join, scale down, watch them leave.",
                 "Capacity follows demand, so idle spend drops.",
                 "a load generator with a 2 to 40 replica step", ("autoNodes.pool", "autoNodes.limits")),
        Scenario("runtime-isolation", "Hardened container runtime", "Node runtime", "virtual", 5, 0.70,
                 "Tenants need privileged containers, and one escape would reach the host.",
                 "Run a privileged pod, attempt a host escape, show it stays inside its sandbox.",
                 "Say yes to privileged workloads without giving away the node.",
                 "a privileged debug pod that tries to read the host filesystem", ("runtime.class", "runtime.userNamespaces")),
        Scenario("bare-metal", "Bare metal provisioning (emulated)", "Bare metal", "virtual", 12, 1.10,
                 "Racked servers wait days before anyone can use them.",
                 "Take an emulated Redfish server from discovered to a Ready Kubernetes node.",
                 "New hardware earns money the same day it is racked.",
                 "three emulated servers with a Redfish endpoint", ("metal.provider", "metal.bootMode")),
        Scenario("multi-cluster-sso", "One console across clusters, with single sign-on", "Platform", "virtual", 8, 0.90,
                 "Access is granted cluster by cluster and nobody can say who has what.",
                 "Sign in with OIDC, see tenant clusters on two control plane clusters, change one group's access once.",
                 "One place to grant and audit access across the fleet.",
                 "two control plane clusters and an OIDC test provider", ("platform.oidc", "platform.connectedClusters")),
        Scenario("gitops-golden-path", "Golden path from a pull request", "GitOps", "virtual", 4, 0.50,
                 "Developers file a ticket and wait to get an environment.",
                 "Merge a pull request, watch Argo CD create a tenant cluster and deploy the app into it.",
                 "Developers self-serve, platform teams keep control through review.",
                 "an Argo CD ApplicationSet with one app per pull request", ("integrations.argocd", "sync.toHost.ingresses")),
        Scenario("gpu-inference", "GPU sharing for inference (real hardware)", "GPU", "gpu", 10, 6.50,
                 "Expensive GPUs sit idle because one tenant holds a whole card.",
                 "Two tenants run inference on slices of one GPU node, show utilisation and isolation.",
                 "More tenants per GPU, so each card earns more.",
                 "two small model servers on MIG slices", ("gpu.operator", "gpu.sharing.strategy")),
    ]
}


def card(s: Scenario) -> dict:
    return {
        "id": s.id, "title": s.title, "area": s.area, "hardware": s.hardware, "ready_minutes": s.ready_minutes, "hourly": s.hourly,
        "value_map": {"pain": s.pain, "capability": s.title, "outcome": s.outcome},
        "script": {"tell": s.pain, "show": s.show, "tell_again": s.outcome},
        "workload": s.workload, "fallback": f"recordings/{s.id}.mp4", "values": list(s.values),
    }
