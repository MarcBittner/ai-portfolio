"""Training on two CPU devices. Writes its state every minute and goes on from there after a stop.

    python -m looktrain.train NAME --seed 1
"""

import os

os.environ.setdefault("XLA_FLAGS", "--xla_force_host_platform_device_count=2")

import argparse  # noqa: E402
import functools  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import jax  # noqa: E402
import numpy as np  # noqa: E402

from lookfinder import world  # noqa: E402
from looktrain import model, samples  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CHECKPOINTS = ROOT / "checkpoints"
DEVICES = 2
LONGEST_RUN = 590
# At most five settings are tried; all of them are written down with their scores.
SETTINGS = {
    "a": {"batch": 256, "rate": 3e-3, "temperature": 0.1, "steps": 1200},
    "b": {"batch": 256, "rate": 3e-3, "temperature": 0.05, "steps": 1200},
    "c": {"batch": 256, "rate": 3e-3, "temperature": 0.2, "steps": 1200},
    "d": {"batch": 256, "rate": 1e-3, "temperature": 0.1, "steps": 1200},
    "e": {"batch": 512, "rate": 3e-3, "temperature": 0.1, "steps": 800},
}


def draw(visitors, size, rng):
    parts = [np.zeros((0, 1))] * 4
    while len(parts[0]) < size:
        more = samples.batch([visitors[i] for i in rng.integers(0, len(visitors), size)], rng)
        parts = more if not parts[0].size else [np.concatenate(p) for p in zip(parts, more)]
    return [p[:size].reshape(DEVICES, size // DEVICES, -1) for p in parts]


def step(w, m, v, t, batch, rate, temperature):
    value, grads = model.device_grads(w, batch, temperature)
    m = jax.tree.map(lambda m, g: 0.9 * m + 0.1 * g, m, grads)
    v = jax.tree.map(lambda v, g: 0.999 * v + 0.001 * g * g, v, grads)
    w = jax.tree.map(
        lambda w, m, v: w - rate * (m / (1 - 0.9**t)) / (jax.numpy.sqrt(v / (1 - 0.999**t)) + 1e-8), w, m, v
    )
    return w, m, v, value


def save(path, done, w, m, v):
    flat = {f"{group}/{k}": np.asarray(x[0]) for group, tree in (("w", w), ("m", m), ("v", v)) for k, x in tree.items()}
    part = path.with_suffix(".part.npz")
    np.savez(part, done=done, **flat)
    part.replace(path)


def run(name, seed):
    s = SETTINGS[name]
    train = world.build()["train"]
    CHECKPOINTS.mkdir(exist_ok=True)
    path = CHECKPOINTS / f"{name}-{seed}.npz"
    w = model.init(seed)
    m = {k: np.zeros_like(x) for k, x in w.items()}
    v = {k: np.zeros_like(x) for k, x in w.items()}
    done = 0
    if path.exists():
        with np.load(path, allow_pickle=False) as f:
            done = int(f["done"])
            w, m, v = ({k: f[f"{g}/{k}"] for k in w} for g in "wmv")
    w, m, v = (jax.tree.map(lambda x: np.stack([x] * DEVICES), tree) for tree in (w, m, v))
    update = jax.pmap(functools.partial(step, temperature=s["temperature"]), axis_name="devices",
                      in_axes=(0, 0, 0, None, 0, None))
    started = saved = time.time()
    while done < s["steps"] and time.time() - started < LONGEST_RUN:
        # Seeded by step, so a run that goes on after a stop draws the same batches.
        batch = draw(train, s["batch"], np.random.default_rng((seed, done)))
        rate = s["rate"] * min(1.0, (done + 1) / 100) * (1 - 0.9 * done / s["steps"])
        w, m, v, value = update(w, m, v, done + 1, batch, rate)
        done += 1
        if time.time() - saved > 60:
            save(path, done, w, m, v)
            saved = time.time()
            print(f"{name}-{seed} step {done} loss {float(value[0]):.3f} after {time.time() - started:.0f}s", flush=True)
    save(path, done, w, m, v)
    print(f"{name}-{seed} step {done} of {s['steps']} loss {float(value[0]):.3f} in {time.time() - started:.0f}s")
    return done


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("name", choices=sorted(SETTINGS))
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    run(args.name, args.seed)
