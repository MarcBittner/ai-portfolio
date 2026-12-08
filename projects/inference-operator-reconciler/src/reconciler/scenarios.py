"""Guided incidents. Each builds a cluster and a trigger from a seed; `truth` is the injected cause and is only read by the eval."""

from __future__ import annotations

from . import cluster as cl
from . import reconcile as rc

INTENTS = [
    "Serve llama 70b for the search team, 8k context, 20 concurrent users, 2 replicas.",
    "Customer support assistant on the 8b model with 32k context and 40 concurrent chats.",
    "Research needs mixtral with fp8, 16k context, 6 concurrent.",
]

KINDS = {
    "kv_oom": "Config: context length larger than the KV cache",
    "quota": "Tenant GPU quota exceeded",
    "no_capacity": "Fragmented capacity: no node has the GPUs",
    "node_loss": "Hardware: GPU fell off the bus (Xid 79)",
    "healthy": "Healthy rollout (must not alert)",
}


def build(kind: str, seed: int = 0) -> dict:
    c = cl.build()
    if kind == "kv_oom":
        spec = dict(name="search-llama70", tenant="search", model="llama-3.1-70b", replicas=1, gpuType="H100-80G", tensorParallelSize=2,
                    maxModelLen=(32768, 40960, 49152, 65536)[seed % 4], expectedConcurrency=20, avgContextTokens=4000)
        return dict(cluster=c, spec=spec, fault=None, truth="kv_oom")
    if kind == "quota":
        spec = dict(name="search-llama70", tenant="search", model="llama-3.1-70b", replicas=4 + seed % 2, gpuType="H100-80G", tensorParallelSize=4,
                    maxModelLen=8192, expectedConcurrency=20, avgContextTokens=2000)
        return dict(cluster=c, spec=spec, fault=None, truth="quota")
    if kind == "no_capacity":
        spec = dict(name="research-llama70", tenant="research", model="llama-3.1-70b", replicas=1, gpuType="A100-80G", tensorParallelSize=8,
                    maxModelLen=131072, expectedConcurrency=64, avgContextTokens=8192)
        return dict(cluster=c, spec=spec, fault=None, truth="no_capacity")
    if kind == "node_loss":
        spec = dict(name="support-llama8", tenant="support", model="llama-3.1-8b", replicas=6 + seed % 2, gpuType="L40S-48G", tensorParallelSize=1,
                    maxModelLen=8192, expectedConcurrency=16, avgContextTokens=2000)
        p = rc.plan(c, spec)
        rc.commit(c, p)
        victim = sorted({n.id for n, _ in c.pods_of(spec["name"])})[seed % 2]
        return dict(cluster=c, spec=spec, fault=dict(node=victim, xid=79), truth="node_loss")
    spec = dict(name="support-llama8", tenant="support", model="llama-3.1-8b", replicas=2 + seed % 3, maxModelLen=8192, expectedConcurrency=16, avgContextTokens=2000)
    return dict(cluster=c, spec=spec, fault=None, truth="healthy")


def run(kind: str, seed: int = 0) -> dict:
    s = build(kind, seed)
    c, spec = s["cluster"], s["spec"]
    node_loss = rc.fail_node(c, s["fault"]["node"], s["fault"]["xid"]) if s["fault"] else None
    d = rc.diagnose(c, spec, node_loss)
    return dict(kind=kind, seed=seed, truth=s["truth"], cluster=c, spec=rc.normalise(spec), diagnosis=d, node_loss=node_loss)
