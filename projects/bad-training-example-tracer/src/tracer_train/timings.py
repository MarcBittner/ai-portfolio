"""Two things timed on the build machine, on one processor core: answering, and per-example gradients.

Run alone, after `make runs`: `make timings`.
"""

import os

os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})

import json
import platform
import time
from pathlib import Path

import numpy as np
import torch
from torch.func import grad, vmap

from . import data, jaxnet, model, train

ROOT = Path(__file__).resolve().parents[2]


def answer_times(weights, requests) -> dict:
    x, _, start = (torch.from_numpy(a) for a in model.encode(requests))
    times = []
    for i in [0] * 50 + list(range(len(x))):
        one = slice(i, i + 1)
        began = time.perf_counter()
        model.answer(weights, None, x[one], start[one])
        times.append((time.perf_counter() - began) * 1000)
    times = times[50:]
    return {"middle_ms": round(float(np.median(times)), 2), "p95_ms": round(float(np.percentile(times, 95)), 2)}


def gradient_times(base, lora, examples, chunk: int = 500) -> dict:
    x, y, start = model.encode(examples)
    jbase, jlora = ({k: np.asarray(v) for k, v in p.items()} for p in (base, lora))
    ints = tuple(a.astype(np.int32) for a in (x, y, start))

    def jax_pass():
        began = time.perf_counter()
        jaxnet.flat_grads(jlora, jbase, *ints, chunk=chunk).block_until_ready()
        return time.perf_counter() - began

    def one_loss(weights, xi, yi, si):
        return model.losses(base, weights, xi[None], yi[None], si[None])[0]

    each = vmap(grad(one_loss), in_dims=(None, 0, 0, 0))

    def torch_pass():
        began = time.perf_counter()
        for i in range(0, len(x), chunk):
            each(lora, *(torch.from_numpy(a[i : i + chunk]) for a in (x, y, start)))
        return time.perf_counter() - began

    first = jax_pass()
    return {"examples": len(x), "jax_first_s": round(first, 2),
            "jax_s": round(float(np.median([jax_pass() for _ in range(5)])), 2),
            "torch_func_s": round(float(np.median([torch_pass() for _ in range(5)])), 2)}


def main() -> None:
    model.deterministic(0)
    sets = data.build()
    base = train.load(ROOT / "artifacts" / "base-1.safetensors")
    lora = train.load(ROOT / "artifacts" / "adapter-1.safetensors")
    # The repaired model of run 1, trained as `make runs` trained it.
    results = json.loads((ROOT / "src" / "tracer" / "results" / "runs.json").read_text())
    left_out = {e["request"] for e in json.loads((ROOT / "src" / "tracer" / "results" / "left_out.json").read_text())
                [: results["meta"]["proposed"]]}
    repaired, _ = train.fine_tune(base, [e for e in sets["training"] if e.text not in left_out], seed=1)
    cpu = next((line.split(":", 1)[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                if line.startswith("model name")), platform.machine())
    out = {
        "machine": f"{cpu}, one core, no GPU",
        "old": answer_times(base, sets["testing"]),
        "repaired": answer_times(model.merge(base, repaired), sets["testing"]),
        "gradients": gradient_times(base, lora, sets["training"]),
    }
    (ROOT / "src" / "tracer" / "results" / "timings.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
