"""vLLM memory model: does this model, at this tensor-parallel size, fit and how many tokens of KV cache remain."""

from __future__ import annotations

GIB = 1024**3
OVERHEAD_GIB = 2.0
TP_CHOICES = (1, 2, 4, 8)

MODELS = {
    "llama-3.1-8b": dict(params_b=8.0, layers=32, kv_heads=8, head_dim=128, native_ctx=131072),
    "qwen2.5-32b": dict(params_b=32.5, layers=64, kv_heads=8, head_dim=128, native_ctx=131072),
    "mixtral-8x7b": dict(params_b=46.7, layers=32, kv_heads=8, head_dim=128, native_ctx=32768),
    "llama-3.1-70b": dict(params_b=70.6, layers=80, kv_heads=8, head_dim=128, native_ctx=131072),
}

GPUS = {
    "L40S-48G": dict(mem_gib=48, cost=1.0, fp8=True),
    "A100-80G": dict(mem_gib=80, cost=2.0, fp8=False),
    "H100-80G": dict(mem_gib=80, cost=3.0, fp8=True),
}
COST_ORDER = sorted(GPUS, key=lambda g: GPUS[g]["cost"])


def kv_bytes_per_token(model: str, quant: str) -> int:
    m = MODELS[model]
    return 2 * m["layers"] * m["kv_heads"] * m["head_dim"] * (1 if quant == "fp8" else 2)


def size(model: str, gpu: str, tp: int, max_len: int, util: float, quant: str, concurrency: int, avg_ctx: int) -> dict:
    m, g = MODELS[model], GPUS[gpu]
    weights_gib = m["params_b"] * 1e9 * (1 if quant == "fp8" else 2) / GIB
    per_gpu_w = weights_gib / tp
    usable = g["mem_gib"] * util
    kv_gib_gpu = usable - per_gpu_w - OVERHEAD_GIB
    bpt = kv_bytes_per_token(model, quant)
    kv_tokens = int(max(kv_gib_gpu, 0) * tp * GIB / bpt)
    need = concurrency * avg_ctx
    err = ""
    if kv_gib_gpu <= 0:
        err = f"weights ({per_gpu_w:.1f} GiB per GPU) do not fit in {usable:.1f} GiB usable at tensor-parallel {tp}"
    elif quant == "fp8" and not g["fp8"]:
        err = f"{gpu} has no native fp8 support"
    elif max_len > kv_tokens:
        err = (f"The model's max seq len ({max_len}) is larger than the maximum number of tokens that can be stored in KV cache "
               f"({kv_tokens})")
    return dict(
        gpu=gpu, tp=tp, weights_gib=round(weights_gib, 1), weights_per_gpu_gib=round(per_gpu_w, 1), kv_per_gpu_gib=round(max(kv_gib_gpu, 0), 1),
        kv_tokens=kv_tokens, kv_bytes_per_token=bpt, needed_tokens=need, concurrency_ok=kv_tokens >= need, error=err, fits=not err,
    )


def feasible_tps(model: str, gpu: str, max_len: int, util: float, quant: str, conc: int, avg: int) -> list[dict]:
    out = []
    for tp in TP_CHOICES:
        if MODELS[model]["kv_heads"] % tp == 0:
            s = size(model, gpu, tp, max_len, util, quant, conc, avg)
            if s["fits"]:
                out.append(s)
    return out
