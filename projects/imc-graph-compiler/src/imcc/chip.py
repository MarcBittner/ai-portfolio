"""Tiling onto analog compute arrays and a simple cost model. The chip is made up."""
from __future__ import annotations

from dataclasses import dataclass
from math import ceil

from .ir import Graph, elements


@dataclass(frozen=True)
class Chip:
    rows: int = 512
    cols: int = 512
    arrays: int = 64
    weight_bits: int = 4
    input_bits: int = 8
    cycle_ns: float = 5.0
    pj_array_cycle: float = 40.0
    pj_sram_byte: float = 1.5
    pj_load_byte: float = 20.0
    sram_bytes_per_ns: float = 32.0
    load_bytes_per_ns: float = 4.0


def plan(graph: Graph, chip: Chip, replicate: bool = True) -> dict:
    named = graph.by_name()
    layers = []
    for n in graph.nodes:
        if n.op not in ("conv2d", "linear"):
            continue
        x = named[n.inputs[0]].shape
        if n.op == "conv2d":
            rows, outs, positions = x[1] * n.attrs["k"] ** 2, n.shape[1], n.shape[2] * n.shape[3]
        else:
            rows, outs, positions = x[-1], n.shape[-1], elements(n.shape[1:-1])
        cols = outs * chip.weight_bits
        down, across = ceil(rows / chip.rows), ceil(cols / chip.cols)
        layers.append(
            {
                "name": n.name,
                "op": n.op + (f"+{n.act}" if n.act else ""),
                "weights": [rows, outs],
                "tiles": [down, across],
                "arrays": down * across,
                "fill": round(100 * rows * cols / (down * across * chip.rows * chip.cols), 1),
                "positions": positions,
                "copies": 1,
            }
        )

    resident = sum(layer["arrays"] for layer in layers) <= chip.arrays
    if resident and replicate:
        spare = chip.arrays - sum(layer["arrays"] for layer in layers)
        while True:
            fits = [x for x in layers if x["arrays"] <= spare and x["copies"] < x["positions"]]
            if not fits:
                break
            slowest = max(fits, key=lambda x: x["positions"] / x["copies"])
            slowest["copies"] += 1
            spare -= slowest["arrays"]

    time_ns = energy_pj = 0.0
    moved = 0
    for layer in layers:
        rounds = 1 if resident else ceil(layer["arrays"] / chip.arrays)
        cycles = ceil(layer["positions"] / layer["copies"]) * chip.input_bits * rounds
        ns = cycles * chip.cycle_ns
        pj = layer["positions"] * chip.input_bits * layer["arrays"] * chip.pj_array_cycle
        if not resident:
            bytes_ = ceil(layer["weights"][0] * layer["weights"][1] * chip.weight_bits / 8)
            ns += bytes_ / chip.load_bytes_per_ns
            pj += bytes_ * chip.pj_load_byte
        layer["us"] = round(ns / 1000, 2)
        time_ns += ns
        energy_pj += pj

    # Each operator left in the graph reads its inputs from SRAM and writes its result (one byte per value).
    for n in graph.nodes:
        if n.op in ("input", "flatten"):
            continue
        bytes_ = sum(elements(named[i].shape) for i in n.inputs) + elements(n.shape)
        moved += bytes_
        time_ns += bytes_ / chip.sram_bytes_per_ns
        energy_pj += bytes_ * chip.pj_sram_byte

    used = sum(layer["arrays"] * layer["copies"] for layer in layers)
    return {
        "layers": layers,
        "resident": resident,
        "arrays_needed": sum(layer["arrays"] for layer in layers),
        "arrays_used": min(used, chip.arrays),
        "nodes": sum(1 for n in graph.nodes if n.op != "input"),
        "sram_kb": round(moved / 1024, 1),
        "latency_us": round(time_ns / 1000, 1),
        "energy_uj": round(energy_pj / 1e6, 2),
    }
