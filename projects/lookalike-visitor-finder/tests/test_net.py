"""The NumPy copy that the page runs gives what the trained JAX network gave, for 200 visitors."""

from pathlib import Path

import numpy as np

from lookfinder import engine, net


def test_numpy_matches_the_trained_network():
    e = engine.Engine()
    with np.load(Path(__file__).with_name("parity.npz"), allow_pickle=False) as f:
        there = f["out"]
    assert len(there) == 200
    here = net.encode(e.weights, [v["views"] for v in e.find[:200]])
    assert np.abs(here - there).max() < 1e-5
