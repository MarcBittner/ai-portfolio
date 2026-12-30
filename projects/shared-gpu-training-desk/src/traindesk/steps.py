"""Why a run is slow, from the timings of one training step on each GPU."""

from statistics import median

LOAD_MS_PER_IMAGE = 2.4  # one loader process reading and resizing one image
GPU_MS_PER_IMAGE = 0.35
GPU_MS_PER_STEP = 14.0  # paid once a step, whatever the batch holds
EXCHANGE_MS = 26.0
WORKERS = 4
BATCHES = (32, 64, 128, 256, 512)
MAX_BATCH = 256  # a 512-image batch does not fit in this model's GPU memory
LOADERS = (2, 4, 8, 16)
CORES = 8  # loaders beyond the cores a GPU has add nothing
SLOW_FACTOR = 2.3

RUNS = {
    "starved": {"name": "Run A: clothing sorter, first try", "batch": 128, "loaders": 2, "slow": None},
    "tiny": {"name": "Run B: clothing sorter, small batches", "batch": 32, "loaders": 8, "slow": None},
    "straggler": {"name": "Run C: clothing sorter, four GPUs", "batch": 256, "loaders": 8, "slow": 3},
}


def timings(batch: int, loaders: int, slow: int | None) -> list[dict]:
    """Milliseconds per step for each GPU: waiting for data, computing, waiting for the others, exchanging."""
    load = batch * LOAD_MS_PER_IMAGE / min(loaders, CORES)
    rows = []
    for w in range(WORKERS):
        compute = (GPU_MS_PER_STEP + batch * GPU_MS_PER_IMAGE) * (SLOW_FACTOR if w == slow else 1.0)
        # Loaders work ahead while the GPU computes; only the shortfall is waited for.
        rows.append({"gpu": w + 1, "data": max(0.0, load - compute), "compute": compute})
    longest = max(r["data"] + r["compute"] for r in rows)
    for r in rows:
        r["others"] = longest - r["data"] - r["compute"]
        r["exchange"] = EXCHANGE_MS
    return rows


def study(run: str, batch: int | None = None, loaders: int | None = None, swap: bool = False) -> dict:
    base = RUNS[run]
    batch = base["batch"] if batch is None else batch
    loaders = base["loaders"] if loaders is None else loaders
    if batch > MAX_BATCH:
        return {"run": run, "error": f"batch {batch}: out of GPU memory. The most that fits is {MAX_BATCH}."}
    rows = timings(batch, loaders, None if swap else base["slow"])
    step = sum(rows[0][k] for k in ("data", "compute", "others", "exchange"))
    data_share = median(r["data"] for r in rows) / step
    fixed_share = (EXCHANGE_MS + GPU_MS_PER_STEP) / step
    busy = [r["compute"] for r in rows]
    spread = max(busy) / median(busy)
    findings = []
    if spread > 1.25:
        w = busy.index(max(busy)) + 1
        findings.append({"code": "slow_worker", "title": f"One slow worker: GPU {w}",
                         "why": f"GPU {w} computes {spread:.1f} times as long as the middle GPU. The other "
                                f"{WORKERS - 1} wait for it at every step.",
                         "fix": "Move the work to another GPU (swap the machine)."})
    if data_share > 0.2:
        findings.append({"code": "data_wait", "title": "Waiting for data",
                         "why": f"{data_share:.0%} of each step the GPUs wait for the next batch of images.",
                         "fix": f"Add loader processes, up to the {CORES} cores each GPU has."})
    if fixed_share > 0.5:
        findings.append({"code": "small_batch", "title": "Batches are too small",
                         "why": f"{fixed_share:.0%} of each step is cost paid once a step (start-up and exchange), "
                                "not work on images.",
                         "fix": f"Use bigger batches, up to {MAX_BATCH}. Check accuracy again: bigger batches "
                                "often need another learning rate."})
    rate = WORKERS * batch / step * 1000
    return {"run": run, "name": base["name"], "batch": batch, "loaders": loaders, "swapped": swap,
            "workers": rows, "step_ms": step, "images_per_s": rate,
            "computing": sum(r["compute"] for r in rows) / (WORKERS * step), "findings": findings}


def compare_fix(run: str, batch: int | None = None, loaders: int | None = None, swap: bool = False) -> dict:
    before, after = study(run), study(run, batch, loaders, swap)
    if "error" not in after:
        after["speedup"] = after["images_per_s"] / before["images_per_s"]
    return {"before": before, "after": after}
