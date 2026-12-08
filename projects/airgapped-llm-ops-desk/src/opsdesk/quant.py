"""GGUF memory estimate: weights from bits per weight, KV cache from the model shape.
Estimates are within about 5 percent of what llama.cpp reports; they are for sizing, not billing."""

MODELS = {
    "3b": {"params_b": 3.2, "layers": 28, "kv_heads": 8, "head_dim": 128},
    "8b": {"params_b": 8.0, "layers": 32, "kv_heads": 8, "head_dim": 128},
    "70b": {"params_b": 70.6, "layers": 80, "kv_heads": 8, "head_dim": 128},
}
BITS = {"Q3_K_M": 3.91, "Q4_K_M": 4.85, "Q5_K_M": 5.69, "Q6_K": 6.56, "Q8_0": 8.5, "F16": 16.0}
OVERHEAD_GB = 0.6
USABLE = 0.92


def estimate(model: str, quant: str, context: int, vram_gb: float, parallel: int = 1) -> dict:
    m = MODELS[model]
    weights = m["params_b"] * BITS[quant] / 8
    kv = 2 * m["layers"] * m["kv_heads"] * m["head_dim"] * context * parallel * 2 / 1e9
    total = weights + kv + OVERHEAD_GB
    return {"model": model, "quant": quant, "context": context, "parallel": parallel,
            "weights_gb": round(weights, 1), "kv_cache_gb": round(kv, 1),
            "total_gb": round(total, 1), "vram_gb": vram_gb,
            "usable_gb": round(vram_gb * USABLE, 1), "fits": total <= vram_gb * USABLE}


def best_fit(model: str, context: int, vram_gb: float, parallel: int = 1) -> str | None:
    for quant in sorted(BITS, key=BITS.get, reverse=True):
        if estimate(model, quant, context, vram_gb, parallel)["fits"]:
            return quant
    return None
