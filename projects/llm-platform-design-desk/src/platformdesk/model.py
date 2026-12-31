import math
from typing import Literal

from pydantic import BaseModel, Field

# name: (parameters in billions, KV megabytes per token at full precision)
MODELS = {"small-8b": (8, 0.13), "mid-70b": (70, 0.33), "large-moe-400b": (400, 0.55)}
# name: (vendor, memory GB, output tokens per second per GPU for a 70B model, made-up $ per GPU hour, AWS instance)
GPUS = {
    "H100": ("NVIDIA", 80, 420, 4.6, "p5.48xlarge"),
    "H200": ("NVIDIA", 141, 560, 5.6, "p5e.48xlarge"),
    "MI300X": ("AMD", 192, 500, 4.2, "on-prem OEM node"),
    "L40S": ("NVIDIA", 48, 130, 1.9, "g6e.48xlarge"),
}
BYTES = {"fp16": 2.0, "fp8": 1.0, "int4": 0.5}
GPUS_PER_NODE = 8
HOURS = 730


class Discovery(BaseModel):
    model: Literal["small-8b", "mid-70b", "large-moe-400b"] = "mid-70b"
    precision: Literal["fp16", "fp8", "int4"] = "fp8"
    peak_rps: float = Field(20, gt=0, le=2000)
    prompt_tokens: int = Field(6000, ge=16, le=200_000)
    output_tokens: int = Field(500, ge=1, le=32_000)
    ttft_s: float = Field(1.5, gt=0, le=60)
    tokens_per_s_user: float = Field(30, gt=0, le=200)
    prefix_reuse: float = Field(0.4, ge=0, le=0.95)
    tenants: int = Field(12, ge=1, le=5000)
    untrusted_tenants: bool = False
    regulated: bool = False
    air_gapped: bool = False
    second_site: bool = False
    batch_jobs: bool = True
    team_runs_k8s: bool = True
    h100_lab_tps: float = Field(0, ge=0, le=20_000)


def size_one(d: Discovery, gpu: str) -> dict:
    params, kv_mb = MODELS[d.model]
    vendor, mem, base_tps, price, instance = GPUS[gpu]
    weights = params * BYTES[d.precision]
    usable = mem * 0.9
    in_flight = max(1.0, d.peak_rps * (d.ttft_s + d.output_tokens / d.tokens_per_s_user))
    tokens_held = d.prompt_tokens * (1 - d.prefix_reuse) + d.output_tokens
    kv_gb = kv_mb * max(BYTES[d.precision], 1.0) / 2 * tokens_held / 1024
    # smallest tensor-parallel size that holds the weights and leaves room for at least four requests
    tp = next((n for n in (1, 2, 4, 8) if n * usable - weights >= 4 * kv_gb), None)
    pp = 1
    if tp is None:
        tp = 8
        pp = next((n for n in (2, 3, 4) if n * 8 * usable - weights >= 4 * kv_gb), 0)
    if not pp:
        return {"gpu": gpu, "fits": False, "why": f"does not fit on {4 * GPUS_PER_NODE} GPUs"}
    gpus = tp * pp
    scaled = d.h100_lab_tps * base_tps / GPUS["H100"][2]
    per_gpu = scaled or base_tps * min(6.0, (70 / params) ** 0.6) * (1.0 if d.precision != "fp16" else 0.65)
    replica_tps = per_gpu * gpus * (0.93 ** math.log2(gpus))
    by_speed = math.ceil(d.peak_rps * d.output_tokens / (replica_tps * 0.75))
    by_memory = math.ceil(in_flight * kv_gb / (gpus * usable - weights))
    needed = max(by_speed, by_memory, 1)
    replicas = needed + 1
    total = replicas * gpus
    nodes = math.ceil(total / GPUS_PER_NODE)
    return {
        "gpu": gpu, "vendor": vendor, "fits": True, "tensor_parallel": tp, "pipeline_parallel": pp,
        "replicas": replicas, "gpus": total, "nodes": nodes, "instance": instance,
        "bound_by": "KV cache memory" if by_memory > by_speed else "output throughput",
        "usd_month": round(nodes * GPUS_PER_NODE * price * HOURS), "in_flight": round(in_flight),
    }


def sizing(d: Discovery) -> list[dict]:
    rows = [size_one(d, g) for g in GPUS if not (g == "MI300X" and not d.air_gapped and not d.regulated)]
    return sorted(rows, key=lambda r: (not r["fits"], r.get("usd_month", 0)))


def decisions(d: Discovery, best: dict) -> list[dict]:
    multi = best["replicas"] >= 4
    nodes_multi = best["pipeline_parallel"] > 1
    out = []

    def add(area, choice, mode, why):
        out.append({"area": area, "choice": choice, "mode": mode, "why": why})

    where = ("On-premises GPU nodes, mirrored registry and model store, no outbound path" if d.air_gapped else
             "On-premises or dedicated cloud region that keeps data in-country" if d.regulated else
             f"AWS, {best['instance']} on EKS")
    add("Where it runs", where, "compose",
        "Air-gapped: nothing may call out." if d.air_gapped else
        "Regulated data decides the site before price does." if d.regulated else
        "No residency limit was stated, so the managed control plane saves operating work.")
    add("Serving engine", "vLLM" + (" with llm-d" if multi and d.team_runs_k8s else ""), "compose",
        ("Several replicas with reused prompts: route to the replica that already holds the prefix."
         if multi and d.team_runs_k8s else "One engine the team can read and debug. Revisit TensorRT-LLM after the lab."))
    add("Parallelism",
        "One GPU per replica" if best["tensor_parallel"] == 1 else
        f"Tensor parallel {best['tensor_parallel']}" + (f", pipeline {best['pipeline_parallel']} across nodes" if nodes_multi else ""),
        "configure",
        "Weights do not fit one node: the fabric between nodes is now part of the latency budget."
        if nodes_multi else "Each replica stays inside one node, so no inter-node fabric on the request path.")
    add("Gateway",
        "Kubernetes Gateway API inference extension on Envoy, LiteLLM for keys and budgets" if multi else
        "LiteLLM with per-tenant keys, rate limits and budgets", "compose",
        f"{d.tenants} tenants need their own key, quota and token count"
        + (" and no hosted fallback provider is allowed." if d.air_gapped else "."))
    add("Tenant isolation",
        "Cluster per trust class, dedicated node pools, no shared GPU memory" if d.untrusted_tenants else
        "Namespace per tenant with quotas and network policy; shared model pool", "build",
        "Tenants run code or weights you do not trust: a namespace is not a boundary for a GPU."
        if d.untrusted_tenants else "Tenants call one shared model: separate them at the gateway and in the logs.")
    add("Scheduling",
        "Slurm for batch on its own node pool beside Kubernetes" if d.batch_jobs else "Kubernetes GPU scheduling only",
        "compose", "Batch work must not evict serving pods at peak." if d.batch_jobs else "Nothing else competes for the GPUs.")
    add("Failover",
        "Second site, warm, gateway health checks move tenants by priority" if d.second_site else
        "One spare replica; a site loss is an outage, written down as a risk", "build" if d.second_site else "accept risk",
        "One replica above the need is already in the GPU count.")
    add("Governance",
        "Token and cost per tenant, audit log of who called what, prompts not stored by default"
        + (", FIPS-validated TLS" if d.regulated else ""), "build",
        "Chargeback and audit questions arrive before the second tenant.")
    return out


def open_questions(d: Discovery) -> list[str]:
    q = []
    if not d.h100_lab_tps:
        q.append("No lab figure yet: throughput per GPU is an assumption. Measure one H100 with the real prompt mix.")
    if d.prefix_reuse > 0.5:
        q.append("Over half the prompt is assumed reused: ask for a sample of real prompts.")
    if not d.team_runs_k8s:
        q.append("Who operates this after handover? The team does not run Kubernetes today.")
    if d.untrusted_tenants and d.tenants > 50:
        q.append("Many untrusted tenants: which of them really need their own cluster?")
    if d.ttft_s < 0.8 and d.prompt_tokens > 4000:
        q.append("A first token under 0.8 s with long prompts may need prefill and decode on separate replicas.")
    return q


def roadmap(d: Discovery, best: dict) -> list[dict]:
    phases = [
        ("Discovery and architecture", 8, "Signed requirements, this design, open questions closed"),
        ("Lab validation", 10, "Measured tokens per second and time to first token on one node"),
        ("Pilot: one tenant", 15, "Gateway, metrics, runbook, one tenant in production"),
        ("Production and handover", 20, "All tenants, quotas, chargeback, on-call handed over"),
    ]
    extra = {}

    def bump(i, days):
        extra[i] = extra.get(i, 0) + days

    if d.air_gapped:
        bump(2, 8), bump(3, 7)
    if d.regulated:
        bump(0, 3), bump(3, 8)
    if d.untrusted_tenants:
        bump(2, 5), bump(3, 10)
    if best["pipeline_parallel"] > 1:
        bump(1, 6)
    if d.batch_jobs:
        bump(3, 5)
    if not d.team_runs_k8s:
        bump(3, 12)
    if d.second_site:
        phases.append(("Second site and failover test", 18, "A failover carried out, not only designed"))
    spread = 1.2 if d.h100_lab_tps else 1.6
    return [{"phase": name, "low": base + extra.get(i, 0), "high": math.ceil((base + extra.get(i, 0)) * spread), "exit": ex}
            for i, (name, base, ex) in enumerate(phases)]


def design(d: Discovery) -> dict:
    rows = sizing(d)
    best = next((r for r in rows if r["fits"]), None)
    if best is None:
        return {"sizing": rows, "best": None, "decisions": [], "roadmap": [], "questions": open_questions(d)}
    return {"sizing": rows, "best": best, "decisions": decisions(d, best), "roadmap": roadmap(d, best),
            "questions": open_questions(d)}
