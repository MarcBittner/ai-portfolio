"""Memory per GPU for each way of cutting one model across a job. Arithmetic only, rough on purpose."""
from dataclasses import dataclass

WEIGHT, GRAD, ADAMW, DTYPE = 2, 2, 8, 2  # bytes per parameter or value
KEPT_PLAIN, KEPT_CHECKPOINTED = 20, 2  # values kept per token, hidden unit and layer
RESERVED_GIB = 4.0
GIB = 2**30


@dataclass
class Job:
    params_b: float
    layers: int
    hidden: int
    tokens: int
    batch: int
    expert_share: float
    experts: int
    gpus: int
    per_node: int
    gpu_gib: float
    checkpointing: bool = True


def memory(job: Job, tp: int, pp: int, ep: int, fsdp: bool) -> dict:
    dp = job.gpus // (tp * pp)
    total = job.params_b * 1e9
    dense = total * (1 - job.expert_share) / (tp * pp)
    expert = total * job.expert_share / (tp * pp)
    if fsdp:
        dense, expert = dense / dp, expert / dp
    else:
        expert /= ep
    state = (dense + expert) * (WEIGHT + GRAD + ADAMW)
    # FSDP gathers the layer being computed back to full weights and gradients.
    gathered = total / job.layers / tp * (WEIGHT + GRAD) if fsdp else 0
    kept = KEPT_CHECKPOINTED if job.checkpointing else KEPT_PLAIN
    activations = job.batch * job.tokens * job.hidden * DTYPE * kept * (job.layers / pp) / tp
    parts = {
        "state": state / GIB,
        "gathered": gathered / GIB,
        "activations": activations / GIB,
        "reserved": RESERVED_GIB,
    }
    need = sum(parts.values())
    return {"tp": tp, "pp": pp, "ep": ep, "fsdp": fsdp, "dp": dp,
            "parts": {k: round(v, 2) for k, v in parts.items()},
            "need_gib": round(need, 1), "fits": need <= job.gpu_gib}


def check(job: Job) -> None:
    if job.gpus % job.per_node:
        raise ValueError("gpus must be a whole number of nodes")
    if job.expert_share and job.experts < 2:
        raise ValueError("experts must be 2 or more when expert_share is above 0")


def layouts(job: Job) -> list[dict]:
    """Every layout that divides the job evenly, the preferred one first."""
    check(job)
    found = []
    for tp in (1, 2, 4, 8, 16):
        if tp > job.per_node or job.per_node % tp:
            continue
        for pp in (1, 2, 4, 8):
            if job.gpus % (tp * pp) or job.layers % pp:
                continue
            dp = job.gpus // (tp * pp)
            eps = [e for e in (1, 2, 4, 8, 16, 32, 64)
                   if job.expert_share and dp % e == 0 and job.experts % e == 0] or [1]
            for ep in eps:
                found.append(memory(job, tp, pp, ep, False))
            # FSDP already spreads the experts over every copy, so expert parallel changes nothing there.
            found.append(memory(job, tp, pp, 1, True))
    # Fits first, then the fewest cuts: pipeline stages cost the most to run, then tensor, then FSDP, then expert.
    # When nothing fits, the smallest need comes first.
    found.sort(key=lambda r: (not r["fits"], 0 if r["fits"] else r["need_gib"], r["pp"], r["tp"], r["fsdp"], r["ep"], r["need_gib"]))
    return found
