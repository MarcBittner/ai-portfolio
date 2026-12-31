"""Analytical performance model of LLM inference on a multi-chip system. Every chip, model and price is invented."""
from dataclasses import dataclass, replace
from math import ceil


@dataclass(frozen=True)
class Net:
    name: str
    params: float
    active: float
    layers: int
    hidden: int
    kv_dim: int
    moe: bool


@dataclass(frozen=True)
class Chip:
    tflops: float
    mem_gbs: float
    mem_gb: float
    link_gbs: float
    link_us: float
    watts: float
    usd: float


@dataclass(frozen=True)
class Load:
    context: int = 32_000
    output: int = 800
    batch: int = 64
    weight_bytes: float = 1.0
    attention: str = "full"
    draft: int = 0
    accept: float = 0.6


NETS = {
    "dense70": Net("Dense, 70B", 70e9, 70e9, 80, 8192, 1024, False),
    "moe700": Net("Mixture of experts, 700B (40B active)", 700e9, 40e9, 60, 7168, 1024, True),
    "moe2t": Net("Mixture of experts, 2T (100B active)", 2e12, 100e9, 90, 12288, 1536, True),
    "moe16t": Net("Mixture of experts, 16T (400B active)", 16e12, 400e9, 128, 16384, 2048, True),
}
CHIPS = {
    "bandwidth": Chip(1500, 6000, 192, 400, 1.5, 900, 30_000),
    "capacity": Chip(800, 2500, 1024, 800, 1.0, 450, 18_000),
}
ATTENTION = {"full": None, "window": 8192, "linear": 64}
USABLE_MEMORY = 0.9


def kv_tokens(load: Load, context: float) -> float:
    cap = ATTENTION[load.attention]
    return context if cap is None else min(context, cap)


def kv_bytes_per_token(net: Net) -> float:
    return 2.0 * net.layers * net.kv_dim


def network_s(net: Net, chip: Chip, chips: int, tokens: float) -> float:
    """Tensor parallel: two collectives per layer, a third for expert routing."""
    if chips < 2:
        return 0.0
    per_layer = 3 if net.moe else 2
    sent = tokens * net.hidden * (chips - 1) / chips
    return net.layers * per_layer * (chip.link_us * 1e-6 + sent / (chip.link_gbs * 1e9))


def step(net: Net, chip: Chip, chips: int, load: Load, batch: int, context: float) -> dict:
    """One decode step for `batch` sequences."""
    queries = load.draft + 1
    kv = kv_tokens(load, context)
    flops = batch * queries * (2 * net.active + 4 * kv * net.kv_dim * net.layers)
    read = net.active * load.weight_bytes + batch * kv * kv_bytes_per_token(net)
    compute = flops / (chips * chip.tflops * 1e12)
    memory = read / (chips * chip.mem_gbs * 1e9)
    network = network_s(net, chip, chips, batch * queries)
    return {"compute": compute, "memory": memory, "network": network, "total": max(compute, memory) + network}


def prefill_s(net: Net, chip: Chip, chips: int, load: Load, prompt: float) -> float:
    chunks = ceil(prompt / 4096)
    kv = kv_tokens(load, prompt)
    flops = prompt * (2 * net.active + 2 * kv * net.kv_dim * net.layers)
    moved = chunks * net.active * load.weight_bytes + prompt * kv_bytes_per_token(net)
    collectives = chunks * network_s(net, chip, chips, prompt / chunks)
    return max(flops / (chips * chip.tflops * 1e12), moved / (chips * chip.mem_gbs * 1e9)) + collectives


def memory_gb(net: Net, load: Load, batch: int) -> tuple[float, float]:
    weights = net.params * load.weight_bytes / 1e9
    cache = batch * kv_tokens(load, load.context + load.output) * kv_bytes_per_token(net) / 1e9
    return weights, cache


def max_batch(net: Net, chip: Chip, chips: int, load: Load) -> int:
    weights, one = memory_gb(net, load, 1)
    return max(0, int((chips * chip.mem_gb * USABLE_MEMORY - weights) / one))


def accepted_per_step(load: Load) -> float:
    return 1 + sum(load.accept**i for i in range(1, load.draft + 1))


def estimate(net: Net, chip: Chip, chips: int, load: Load) -> dict:
    room = max_batch(net, chip, chips, load)
    weights, cache = memory_gb(net, load, load.batch)
    have = chips * chip.mem_gb * USABLE_MEMORY
    out = {"weights_gb": weights, "cache_gb": cache, "have_gb": have, "max_batch": room}
    if room < 1:
        short = weights + memory_gb(net, load, 1)[1]
        return out | {"fits": False, "min_chips": ceil(short / (chip.mem_gb * USABLE_MEMORY))}
    batch = min(load.batch, room)
    parts = step(net, chip, chips, load, batch, load.context + load.output / 2)
    total = batch * accepted_per_step(load) / parts["total"]
    share = {"compute": 0.0, "memory": 0.0, "network": parts["network"] / parts["total"]}
    bound = "compute" if parts["compute"] >= parts["memory"] else "memory"
    share[bound] = parts[bound] / parts["total"]
    watts = chips * chip.watts
    per_hour = chips * chip.usd / (3 * 8760 * 0.6) + watts / 1000 * 1.3 * 0.08
    return out | {
        "fits": True,
        "batch": batch,
        "step_ms": parts["total"] * 1000,
        "parts_ms": {k: parts[k] * 1000 for k in ("compute", "memory", "network")},
        "share": share,
        "bottleneck": max(share, key=share.get),
        "tokens_s": total,
        "user_tokens_s": accepted_per_step(load) / parts["total"],
        "ttft_s": prefill_s(net, chip, chips, load, load.context),
        "joules_token": watts / total,
        "usd_mtok": per_hour / 3600 / total * 1e6,
    }


# Invented silicon cost of +25% on each knob, in mm2, so the gains can be ranked per area.
KNOBS = {
    "Compute (+25% TFLOPS)": ("tflops", 1.25, lambda c: 0.25 * c.tflops * 0.2),
    "Memory bandwidth (+25%)": ("mem_gbs", 1.25, lambda c: 0.25 * c.mem_gbs * 0.03),
    "Memory capacity (+25%)": ("mem_gb", 1.25, lambda c: 0.25 * c.mem_gb * 0.12),
    "Link bandwidth (+25%)": ("link_gbs", 1.25, lambda c: 0.25 * c.link_gbs * 0.15),
    "Link latency (-25%)": ("link_us", 0.75, lambda c: 30.0),
}


def spend(net: Net, chip: Chip, chips: int, load: Load) -> list[dict]:
    """Capacity pays off only through a larger batch, so each variant runs at the batch its memory allows, up to the one asked for."""
    base = estimate(net, chip, chips, load)
    if not base["fits"]:
        return []
    rows = []
    for label, (field, factor, area) in KNOBS.items():
        new = estimate(net, replace(chip, **{field: getattr(chip, field) * factor}), chips, load)
        gain = (new["tokens_s"] / base["tokens_s"] - 1) * 100
        rows.append({"knob": label, "gain_pct": gain, "mm2": area(chip), "gain_per_100mm2": gain / area(chip) * 100})
    return sorted(rows, key=lambda r: -r["gain_per_100mm2"])


def techniques(net: Net, chip: Chip, chips: int, load: Load) -> list[dict]:
    options = [
        ("As set", load),
        ("Speculative decoding, 4 drafted", replace(load, draft=4)),
        ("Sliding-window attention", replace(load, attention="window")),
        ("Linear / state-space attention", replace(load, attention="linear")),
        ("4-bit weights", replace(load, weight_bytes=0.5)),
        ("Batch x4", replace(load, batch=min(load.batch * 4, 1024))),
    ]
    return [{"name": name} | estimate(net, chip, chips, variant) for name, variant in options]
