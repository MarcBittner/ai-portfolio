"""Runs each researcher assumption against a prototype or a rewrite and records the result."""

import hashlib
import inspect
import json
import math
from collections.abc import Callable
from dataclasses import asdict, dataclass
from functools import cache

from promogate import physics as ph


@dataclass(frozen=True)
class Check:
    id: str
    kind: str  # "unit" is the usual engineering test, "assumption" is the researcher's
    claim: str
    why: str
    measured: str
    limit: str
    passed: bool


def _check(cid, kind, claim, why, value, limit, fmt="{:.2e}") -> Check:
    return Check(cid, kind, claim, why, fmt.format(value), "at most " + fmt.format(limit), value <= limit)


def _orbit_checks(run: Callable, dt_factor: int) -> list[Check]:
    start = ph.orbit_start()
    base_dt = 0.01
    dt = base_dt * dt_factor
    e0 = ph.orbit_energy(start)

    ref = ph.orbit_verlet(start, base_dt / 20, 20_000)
    short = run(start, dt, 1000 // dt_factor)
    miss = math.dist(short[:2], ref[:2])

    state, worst = start, 0.0
    for _ in range(100):
        state = run(state, dt, 2000 // dt_factor)
        worst = max(worst, abs((ph.orbit_energy(state) - e0) / e0))

    again = run(start, dt, 1000 // dt_factor)
    return [
        _check("short", "unit", "Position after a short run matches a fine reference",
               "The usual regression test an engineer writes.", miss, 0.02),
        _check("energy", "assumption", "Energy stays bounded over 300 orbits",
               "Orbits are studied over very long times. An error that grows without limit "
               "turns a stable planet into a falling one.", worst, 1e-3),
        _check("repeat", "assumption", "Same inputs give the same bits",
               "A result nobody can reproduce cannot be cited.",
               math.dist(short, again), 0.0),
    ]


def _heat_checks(run: Callable, r: float) -> list[Check]:
    start = ph.rod_start()
    total_time = 120.0  # in units of dx^2/alpha
    steps = round(total_time / r)
    end = run(start, r, steps)
    ref = ph.heat_explicit(start, 0.1, round(total_time / 0.1))
    peak_error = abs(max(end) - max(ref))

    u, undershoot = start, 0.0
    for _ in range(steps):
        u = run(u, r, 1)
        undershoot = max(undershoot, -min(u))

    return [
        _check("total", "unit", "Total heat is unchanged",
               "The usual conservation test an engineer writes.",
               abs(math.fsum(end) - math.fsum(start)), 1e-6),
        _check("maxprinciple", "assumption", "No point ever gets colder than the coldest start",
               "Heat cannot flow out of a cold spot by itself. A negative value is numerics, "
               "not physics.", undershoot, 1e-12),
        _check("profile", "assumption", "Peak temperature agrees with a fine reference",
               "The peak is the quantity the experiment measures.", peak_error, 5e-3),
    ]


def _decay_checks(run: Callable) -> list[Check]:
    seed = 7
    expected = ph.ATOMS * 0.5 ** (ph.ELAPSED / ph.HALF_LIFE)
    sigma = math.sqrt(expected * (1 - expected / ph.ATOMS))
    counts = [run(seed, w) for w in (1, 4, 16)]
    return [
        _check("analytic", "unit", "Count agrees with the decay law",
               "The usual sanity test an engineer writes.",
               abs(counts[1] - expected) / sigma, 3.0, "{:.2f} sigma"),
        _check("workers", "assumption", "The answer does not depend on how many workers ran it",
               "A published number must be the same on a laptop and on a cluster.",
               max(counts) - min(counts), 0, "{:.0f} atoms apart"),
    ]


@dataclass(frozen=True)
class Version:
    id: str
    label: str
    change: str
    run: Callable
    checks: Callable


@dataclass(frozen=True)
class Capability:
    id: str
    title: str
    question: str
    squad: str
    milestone: str
    decision: str
    versions: tuple[Version, ...]


CAPABILITIES = (
    Capability(
        "orbit", "Long-run orbit integrator", "Does a test body stay in its orbit?",
        "Physicist A · 2 engineers", "Service the simulation team can call",
        "Ship the version that keeps the physicist's energy bound.",
        (
            Version("prototype", "Researcher's prototype", "Velocity Verlet, two force calls per step.",
                    ph.orbit_verlet, lambda f: _orbit_checks(f, 1)),
            Version("rk4", "Rewrite 1: higher-order solver",
                    "Runge-Kutta 4 with five times the step: fewer force calls, closer on short runs.",
                    ph.orbit_rk4, lambda f: _orbit_checks(f, 5)),
            Version("reuse", "Rewrite 2: reuse the force",
                    "Same scheme, one force call per step instead of two.",
                    ph.orbit_verlet_reuse, lambda f: _orbit_checks(f, 1)),
        ),
    ),
    Capability(
        "heat", "Heat diffusion solver", "How fast does a hot spot spread along a rod?",
        "Physicist B · 1 engineer · 1 infrastructure", "Ten times fewer steps",
        "Take the implicit solver at a moderate step; drop the oversized one.",
        (
            Version("prototype", "Researcher's prototype", "Explicit scheme, small steps (r = 0.4).",
                    ph.heat_explicit, lambda f: _heat_checks(f, 0.4)),
            Version("bigstep", "Rewrite 1: bigger step",
                    "Same scheme with r = 0.51 to save a fifth of the steps.",
                    ph.heat_explicit, lambda f: _heat_checks(f, 0.51)),
            Version("implicit", "Rewrite 2: implicit solver",
                    "Backward Euler with r = 4, ten times fewer steps.",
                    ph.heat_implicit, lambda f: _heat_checks(f, 4.0)),
        ),
    ),
    Capability(
        "decay", "Parallel decay simulation", "How many atoms are left after seven minutes?",
        "Physicist C · 2 engineers", "Run on many workers",
        "Seed by block of work, never by worker.",
        (
            Version("prototype", "Researcher's prototype", "One random stream on one machine.",
                    ph.decay_sequential, _decay_checks),
            Version("perworker", "Rewrite 1: one seed per worker",
                    "Each worker gets its own random stream.",
                    ph.decay_seed_per_worker, _decay_checks),
            Version("perblock", "Rewrite 2: one seed per block",
                    "Random streams belong to fixed blocks of atoms.",
                    ph.decay_seed_per_block, _decay_checks),
        ),
    ),
)


def find(cap_id: str, version_id: str) -> tuple[Capability, Version]:
    for cap in CAPABILITIES:
        for version in cap.versions:
            if (cap.id, version.id) == (cap_id, version_id):
                return cap, version
    raise KeyError(f"{cap_id}/{version_id}")


def digest(value: object) -> str:
    text = value if isinstance(value, str) else json.dumps(value, sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()[:12]


@cache
def evaluate(cap_id: str, version_id: str) -> dict:
    cap, version = find(cap_id, version_id)
    checks = version.checks(version.run)
    failed = [c.claim for c in checks if not c.passed]
    results = [asdict(c) for c in checks]
    return {
        "capability": cap.id,
        "version": version.id,
        "checks": results,
        "failed": failed,
        "unit_passed": all(c.passed for c in checks if c.kind == "unit"),
        "promotable": not failed and version.id != "prototype",
        "provenance": {
            "code": digest(inspect.getsource(version.run)),
            "checks": digest([[c.id, c.limit] for c in checks]),
            "results": digest(results),
        },
    }
