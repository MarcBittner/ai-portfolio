"""Allreduce timing model, fitted to a benchmark, then applied to training and serving steps."""
import math
from statistics import median

SLOW = 1.3
MAX_LINES = 200


def parse(text: str, field: str) -> list[tuple[int, float]]:
    rows: dict[int, float] = {}
    lines = text.splitlines()
    if len(lines) > MAX_LINES:
        raise ValueError(f"{field}: more than {MAX_LINES} lines")
    for no, line in enumerate(lines, 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.replace(",", " ").split()
        try:
            size, lat = float(parts[0]), float(parts[1])
        except (ValueError, IndexError):
            raise ValueError(f"{field}: line {no} needs a size in bytes and a time in microseconds") from None
        if not (1 <= size <= 1e10 and 0 < lat <= 1e9):
            raise ValueError(f"{field}: line {no} is out of range (size 1 to 1e10 bytes, time above 0)")
        rows[int(size)] = lat
    if len(rows) < 4:
        raise ValueError(f"{field}: needs at least 4 different message sizes")
    return sorted(rows.items())


def terms(n: float, ranks: int) -> list[tuple[str, float, float]]:
    """(algorithm, latency count, bytes on the wire) for one allreduce."""
    hops = math.ceil(math.log2(ranks))
    return [("recursive doubling", hops, n * hops), ("reduce-scatter and gather", 2 * hops, 2 * n * (ranks - 1) / ranks)]


def allreduce_us(n: float, ranks: int, alpha: float, beta: float) -> float:
    if ranks < 2:
        return 0.0
    return min(a * alpha + b * beta for _, a, b in terms(n, ranks))


def fit(rows: list[tuple[int, float]], ranks: int) -> dict:
    """Latency (us) and time per byte (us) by least squares on relative error; slow points count for less."""
    alpha = rows[0][1] / terms(rows[0][0], ranks)[0][1]
    beta = rows[-1][1] / terms(rows[-1][0], ranks)[1][2]
    for _ in range(40):
        saa = sab = sbb = sa = sb = 0.0
        for n, t in rows:
            _, a, b = min(terms(n, ranks), key=lambda x: x[1] * alpha + x[2] * beta)
            rel = (t - a * alpha - b * beta) / t
            w = min(1.0, 0.05 / max(abs(rel), 1e-9))
            a, b = a / t, b / t
            saa, sab, sbb, sa, sb = saa + w * a * a, sab + w * a * b, sbb + w * b * b, sa + w * a, sb + w * b
        det = saa * sbb - sab * sab
        if det <= 0:
            break
        alpha, beta = max((sa * sbb - sb * sab) / det, 1e-3), max((sb * saa - sa * sab) / det, 1e-9)
    points = []
    for n, t in rows:
        model = allreduce_us(n, ranks, alpha, beta)
        algo = min(terms(n, ranks), key=lambda x: x[1] * alpha + x[2] * beta)[0]
        points.append({"size": n, "measured": t, "model": model, "ratio": t / model, "algorithm": algo,
                       "slow": t / model > SLOW})
    errs = [abs(p["ratio"] - 1) for p in points if not p["slow"]]
    return {"alpha_us": alpha, "beta_us": beta, "gbytes_s": 1e-3 / beta, "points": points,
            "error": median(errs) if errs else 1.0}


def checks(f: dict, link_gbit: float) -> list[str]:
    out = []
    slow = [p for p in f["points"] if p["slow"]]
    small = [p for p in slow if p["size"] <= 4096]
    mid = [p for p in slow if 4096 < p["size"] < 1 << 20]
    big = [p for p in slow if p["size"] >= 1 << 20]
    if small:
        out.append(f"{len(small)} small-message size(s) are slow: check completion queue interrupt moderation, "
                   "CPU pinning and power states.")
    if mid:
        out.append(f"{len(mid)} mid-size message(s) are slow: check the eager to rendezvous threshold and the "
                   "collective algorithm the library picks there.")
    if big:
        out.append(f"{len(big)} large message(s) are slow: check congestion control (ECN), pacing and "
                   "whether direct GPU to network transfers are active.")
    share = f["gbytes_s"] / (link_gbit / 8)
    if share < 0.7:
        out.append(f"The fitted bandwidth is {share:.0%} of the link rate: check the PCIe path, direct GPU to "
                   "network transfers and the number of rails in use.")
    elif share > 1.05:
        out.append(f"The fitted bandwidth is {share:.0%} of the link rate: check the link rate and rank count "
                   "you entered.")
    return out


def training_step(f: dict, ranks: int, w: dict) -> dict:
    grad = w["params_billion"] * 1e9 * w["bytes_per_value"]
    bucket = min(w["bucket_mb"] * 2**20, grad)
    comm = grad / bucket * allreduce_us(bucket, ranks, f["alpha_us"], f["beta_us"]) / 1000
    compute = w["compute_ms"]
    step = compute + max(0.0, comm - compute * w["overlap"])
    return {"gpus": ranks, "comm_ms": comm, "step_ms": step, "efficiency": compute / step,
            "message_bytes": bucket}


def serving_step(f: dict, ranks: int, w: dict) -> dict:
    msg = w["batch"] * w["hidden"] * w["bytes_per_value"]
    comm = 2 * w["layers"] * allreduce_us(msg, ranks, f["alpha_us"], f["beta_us"]) / 1000
    compute = w["token_compute_ms"] / ranks
    step = compute + comm
    return {"gpus": ranks, "comm_ms": comm, "step_ms": step, "efficiency": compute / step,
            "tokens_s": w["batch"] * 1000 / step, "message_bytes": msg}


GPUS = {"training": [2, 8, 32, 128, 512, 1024], "serving": [1, 2, 4, 8, 16]}


def verdict(a: dict, b: dict, ea: float, eb: float) -> str:
    margin = ea * a["comm_ms"] + eb * b["comm_ms"]
    gap = a["step_ms"] - b["step_ms"]
    if abs(gap) <= margin:
        return "too close"
    return "B" if gap > 0 else "A"


def compare(fa: dict, fb: dict, kind: str, w: dict) -> list[dict]:
    step = training_step if kind == "training" else serving_step
    out = []
    for g in GPUS[kind]:
        a, b = step(fa, g, w), step(fb, g, w)
        out.append({"gpus": g, "a": a, "b": b, "faster": verdict(a, b, fa["error"], fb["error"])})
    return out


def brief(res: dict, kind: str, ranks: int) -> str:
    fa, fb, rows = res["a"], res["b"], res["rows"]
    name = "Data-parallel training step" if kind == "training" else "Tensor-parallel token step"
    lines = [f"# {name}: Fabric A against Fabric B", "", "## Measured, then fitted"]
    for key, f in (("A", fa), ("B", fb)):
        slow = sum(p["slow"] for p in f["points"])
        lines.append(f"- Fabric {key}: {f['alpha_us']:.2f} us per message, {f['gbytes_s']:.1f} GB/s, "
                     f"model within {f['error']:.0%} on the typical size, {slow} slow size(s) left unexplained.")
    lines += ["", "## Modelled"]
    for r in rows:
        if r["gpus"] < 2:
            continue
        who = "no difference the fit can support" if r["faster"] == "too close" else f"Fabric {r['faster']} is faster"
        lines.append(f"- {r['gpus']} GPUs: A {r['a']['step_ms']:.2f} ms, B {r['b']['step_ms']:.2f} ms; {who}.")
    lines += ["", "## Do not claim yet",
              f"- Anything beyond {ranks} ranks is a model, not a measurement. Run the benchmark at that size first.",
              "- The model leaves out congestion between jobs, topology and the time to add the numbers."]
    if any(p["slow"] for f in (fa, fb) for p in f["points"]):
        lines.append("- Explain or repair the slow message sizes before publishing a comparison.")
    return "\n".join(lines) + "\n"
