import time
from functools import lru_cache
from itertools import pairwise

import dimod
import minorminer
from dwave.graphs import pegasus_graph
from dwave.samplers import SimulatedAnnealingSampler

from .rules import score
from .scenario import DAYS, SLOTS, Scenario


def var(i: int, slot: str) -> str:
    return f"x|{i}|{slot}"


def build_bqm(s: Scenario, penalty: float) -> dimod.BinaryQuadraticModel:
    """Cost of 1 per shift against preference, plus `penalty` times each squared rule breach."""
    bqm = dimod.BinaryQuadraticModel("BINARY")
    available = set(s.available())
    for i, slot in sorted(available):
        bqm.add_variable(var(i, slot), 0.0 if s.drivers[i].prefers in ("either", slot[4:]) else 1.0)

    for slot in SLOTS:
        terms = [(var(i, slot), 1) for i in range(len(s.drivers)) if (i, slot) in available]
        if terms:
            bqm.add_linear_equality_constraint(terms, lagrange_multiplier=penalty, constant=-s.demand[slot])

    pairs = [(f"{d}-AM", f"{d}-PM") for d in DAYS]
    if s.rest_rule:
        pairs += [(f"{a}-PM", f"{b}-AM") for a, b in pairwise(DAYS)]
    for i in range(len(s.drivers)):
        for first, second in pairs:
            if (i, first) in available and (i, second) in available:
                bqm.add_quadratic(var(i, first), var(i, second), penalty)

    for i, d in enumerate(s.drivers):
        terms = [(var(i, slot), 1) for slot in SLOTS if (i, slot) in available]
        # A range the driver cannot reach is left to the rule check, which reports it.
        if not terms or d.min_shifts > len(terms):
            continue
        bqm.add_linear_inequality_constraint(
            terms, lagrange_multiplier=penalty, label=f"hours{i}", lb=d.min_shifts, ub=min(d.max_shifts, len(terms))
        )
    return bqm


def model_size(s: Scenario, bqm: dimod.BinaryQuadraticModel) -> dict:
    decisions = len(s.available())
    return {
        "variables": bqm.num_variables,
        "decision_variables": decisions,
        "slack_variables": bqm.num_variables - decisions,
        "couplers": bqm.num_interactions,
    }


def anneal(s: Scenario, penalty: float, reads: int, sweeps: int, seed: int) -> dict:
    bqm = build_bqm(s, penalty)
    started = time.perf_counter()
    samples = SimulatedAnnealingSampler().sample(bqm, num_reads=reads, num_sweeps=sweeps, seed=seed)
    elapsed = time.perf_counter() - started

    keys = [(i, slot, var(i, slot)) for i, slot in s.available()]
    column = {v: n for n, v in enumerate(samples.variables)}
    best, feasible = None, 0
    for row, count in zip(samples.record.sample, samples.record.num_occurrences):
        result = score(s, {(i, slot) for i, slot, v in keys if row[column[v]]})
        feasible += int(count) if result["broken"] == 0 else 0
        if best is None or (result["broken"], result["against_preference"]) < (best["broken"], best["against_preference"]):
            best = result
    return {
        **best,
        "feasible_reads": feasible,
        "reads": reads,
        "solve_ms": round(elapsed * 1000),
        "model": model_size(s, bqm),
    }


@lru_cache(maxsize=1)
def hardware_graph():
    return pegasus_graph(16)


def embed(s: Scenario, penalty: float) -> dict:
    """Minor-embed the model's interaction graph onto the Pegasus P16 annealer topology."""
    bqm = build_bqm(s, penalty)
    edges = list(bqm.quadratic) + [(v, v) for v in bqm.variables]
    target = hardware_graph()
    started = time.perf_counter()
    chains = minorminer.find_embedding(edges, target.edges, random_seed=7, timeout=90, tries=1, chainlength_patience=2)
    elapsed = time.perf_counter() - started
    lengths = [len(c) for c in chains.values()]
    return {
        "fits": bool(chains),
        "logical_variables": bqm.num_variables,
        "physical_qubits": sum(lengths),
        "longest_chain": max(lengths, default=0),
        "hardware_qubits": target.number_of_nodes(),
        "embed_ms": round(elapsed * 1000),
    }
