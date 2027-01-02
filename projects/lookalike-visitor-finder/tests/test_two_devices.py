"""Two devices with 8 visitors each must learn the same as one device with 16."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("jax")

SRC = Path(__file__).resolve().parents[1] / "src"
CHECK = """
import sys
import jax
jax.config.update("jax_enable_x64", True)
import numpy as np
from lookfinder import world
from looktrain import model, samples

visitors = world.build()["train"]
batch = samples.batch(visitors[:40], np.random.default_rng(3))
batch = [x[:16] for x in batch]
w = {k: v.astype(np.float64) for k, v in model.init(1).items()}
one, one_grads = jax.value_and_grad(model.loss)(w, batch, 0.1)
shares = [x.reshape(2, 8, -1) for x in batch]
gather = sys.argv[1] == "with"
two = jax.pmap(lambda b: model.device_grads(jax.tree.map(jax.numpy.asarray, w), b, 0.1, gather), axis_name="devices")
value, grads = two(shares)
print(abs(float(value[0]) - float(one)), max(float(np.abs(grads[k][0] - one_grads[k]).max()) for k in w))
"""


def gap(mode):
    env = {**os.environ, "XLA_FLAGS": "--xla_force_host_platform_device_count=2", "PYTHONPATH": str(SRC)}
    out = subprocess.run(
        [sys.executable, "-c", CHECK, mode], check=False, env=env, capture_output=True, text=True, timeout=200
    )
    assert out.returncode == 0, out.stderr[-2000:]
    return [float(x) for x in out.stdout.split()]


def test_two_devices_equal_one():
    loss_gap, gradient_gap = gap("with")
    assert loss_gap < 1e-9
    assert gradient_gap < 1e-9


def test_gathering_without_gradient_learns_something_else():
    loss_gap, gradient_gap = gap("without")
    assert loss_gap < 1e-9  # the loss looks right, which is why nobody notices
    assert gradient_gap > 1e-4
