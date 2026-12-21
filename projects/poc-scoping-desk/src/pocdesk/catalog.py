"""Candidate architectures with planning estimates.

The figures are first-pass planning numbers for a signal-processing port, not benchmarks: the spikes
in the plan exist to replace them with measurements before any commitment is made.
"""
from __future__ import annotations

CANDIDATES = [
    {
        "id": "cpu-port",
        "name": "Hand-ported C++ on an embedded ARM CPU",
        "latency_ms": 38.0, "power_w": 12.0, "unit_cost_k": 3.0, "weeks": 14, "assurance": 3,
        "needs_network": False, "cert_ready": True,
        "unknowns": ["Vectorised kernel throughput on the target core"],
        "note": "Lowest risk toolchain, slowest path to the latency target.",
    },
    {
        "id": "gpu-generated",
        "name": "Generated CUDA kernels on an embedded GPU module",
        "latency_ms": 6.0, "power_w": 28.0, "unit_cost_k": 4.5, "weeks": 9, "assurance": 4,
        "needs_network": False, "cert_ready": False,
        "unknowns": ["Numerical equivalence of generated kernels against the reference outputs", "Sustained clocks at the thermal limit"],
        "note": "Fastest to a working demo; assurance relies on independent equivalence checking of every kernel.",
    },
    {
        "id": "fpga-hls",
        "name": "High-level-synthesis pipeline on an FPGA fabric",
        "latency_ms": 1.5, "power_w": 9.0, "unit_cost_k": 7.5, "weeks": 22, "assurance": 4,
        "needs_network": False, "cert_ready": True,
        "unknowns": ["Fixed-point error budget", "Timing closure at the target clock"],
        "note": "Best latency and power, longest schedule and highest unit cost.",
    },
    {
        "id": "ground-offload",
        "name": "Stream samples to a ground server and process there",
        "latency_ms": 85.0, "power_w": 6.0, "unit_cost_k": 1.5, "weeks": 6, "assurance": 2,
        "needs_network": True, "cert_ready": False,
        "unknowns": ["Link availability and jitter"],
        "note": "Cheapest and quickest, but depends on a network the mission may not have.",
    },
]

CRITERIA_LABELS = {
    "latency": "Latency margin",
    "power": "Power margin",
    "cost": "Unit cost",
    "schedule": "Time to proof of concept",
    "assurance": "Assurance evidence",
}
