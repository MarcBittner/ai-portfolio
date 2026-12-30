"""Made-up benchmark runs on 8 ranks. No real fabric was measured."""
from .model import allreduce_us

SIZES = [8 * 4**i for i in range(13)]
NOISE = [1.02, 0.97, 1.01, 1.03, 0.98, 1.0, 0.99, 1.02, 0.98, 1.01, 0.99, 1.02, 0.98]


def run(alpha: float, gbytes_s: float, slow: dict[int, float], shift: int) -> str:
    lines = ["# made-up data: allreduce, 8 ranks", "# size_bytes  avg_latency_us"]
    for i, n in enumerate(SIZES):
        t = allreduce_us(n, 8, alpha, 1e-3 / gbytes_s) * NOISE[(i + shift) % len(NOISE)] * slow.get(n, 1.0)
        lines.append(f"{n} {t:.2f}")
    return "\n".join(lines) + "\n"


def sample() -> dict:
    return {
        "a": run(1.3, 40.0, {8192: 1.8, 32768: 1.6}, 0),
        "b": run(2.6, 46.0, {}, 5),
        "ranks": 8, "link_a_gbit": 400, "link_b_gbit": 400,
        "training": {"params_billion": 8, "bytes_per_value": 2, "bucket_mb": 64, "compute_ms": 900, "overlap": 0.3},
        "serving": {"batch": 1, "hidden": 4096, "layers": 32, "bytes_per_value": 2, "token_compute_ms": 40},
    }
