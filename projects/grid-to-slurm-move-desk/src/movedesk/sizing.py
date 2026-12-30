"""Request sizes from past runs, and how many such jobs one node holds."""

import csv
import io
import math

NODE = {"cores": 64, "mem_gb": 512, "gpus": 4}
FIELDS = ("elapsed_min", "max_rss_gb", "cores_used", "gpu_util_pct")
MIN_RUNS, MAX_RUNS = 5, 500


class HistoryError(ValueError):
    pass


def parse_history(text):
    if not text.strip():
        return []
    reader = csv.DictReader(io.StringIO(text.strip()))
    if not reader.fieldnames or [f.strip() for f in reader.fieldnames] != list(FIELDS):
        raise HistoryError("first line must be " + ",".join(FIELDS))
    runs = []
    for number, row in enumerate(reader, start=2):
        try:
            run = {k.strip(): float(v) for k, v in row.items()}
        except (TypeError, ValueError, AttributeError):
            raise HistoryError(f"line {number} needs four numbers") from None
        if not all(math.isfinite(v) and 0 <= v <= 1e6 for v in run.values()):
            raise HistoryError(f"line {number} has a number out of range")
        runs.append(run)
        if len(runs) > MAX_RUNS:
            raise HistoryError(f"more than {MAX_RUNS} runs")
    return runs


def p95(values):
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def node_fit(req):
    """Jobs of this size on one node, or the nodes one MPI job needs."""
    cpus = req["tasks"] * req["cpus"]
    mem = None if req["mem_gb"] is None else req["mem_gb"] * (cpus if req["per_slot"] else 1)
    limits = {"cores": NODE["cores"] / cpus}
    if mem:
        limits["memory"] = NODE["mem_gb"] / mem
    if req["gpus"]:
        limits["GPUs"] = NODE["gpus"] / req["gpus"]
    tightest = min(limits, key=limits.get)
    out = {"cpus": cpus, "mem_gb": None if mem is None else round(mem, 1), "seconds": req["seconds"],
           "per_node": int(limits[tightest]), "nodes": 0, "limited_by": tightest}
    if out["per_node"] == 0:
        out["nodes"] = math.ceil(max(1 / v for v in limits.values()))
    return out


def suggest(req, runs):
    """None when there are too few runs. Peak use, 95th percentile, with headroom."""
    if len(runs) < MIN_RUNS:
        return None
    cpus = req["cpus"] if req["mpi"] else max(1, math.ceil(p95([r["cores_used"] for r in runs])))
    slots = req["tasks"] if req["mpi"] else cpus
    per_slot = req["mpi"] or cpus > 1
    peak = p95([r["max_rss_gb"] for r in runs])
    # max_rss is read as the peak of one rank for MPI jobs, of the whole job otherwise.
    total = peak * 1.2 * (slots if req["mpi"] else 1)
    mem = max(1, math.ceil(total / slots) if per_slot else math.ceil(total))
    seconds = max(1, math.ceil(p95([r["elapsed_min"] for r in runs]) * 1.5 / 30)) * 1800
    return {"cpus": cpus, "mem_gb": mem, "seconds": seconds, "per_slot": per_slot}


def gpu_note(req, runs):
    if not req["gpus"] or len(runs) < MIN_RUNS:
        return ""
    mean = sum(r["gpu_util_pct"] for r in runs) / len(runs)
    tail = " Under 40%: look at data loading, or share the card (MPS or MIG)." if mean < 40 else ""
    return f"Mean GPU use over {len(runs)} runs: {mean:.0f}%.{tail}"
