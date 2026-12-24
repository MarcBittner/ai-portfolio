"""Flow-level model of a two-tier fabric: load on every shared link, plus a fluid incast queue.

It is not a packet simulator. It answers which links are shared, by how many flows, and what that costs."""
from __future__ import annotations

import random
from collections import defaultdict

from .design import FIBRE_US_PER_M, GPUS_PER_SERVER, Requirement, lossless

SHIFT_SAMPLES = 12
QUEUE_PAIRS = 4


def _path(src: int, dst: int, plan: dict, spray: bool, failed: set, rng: random.Random) -> list[tuple]:
    down = plan["downlinks_per_leaf"]

    def leaf(g: int) -> int:
        server, rail = g // GPUS_PER_SERVER, g % GPUS_PER_SERVER
        return (server // down) * GPUS_PER_SERVER + rail

    a, b = leaf(src), leaf(dst)
    path = [(("nic-out", src), 1.0), (("nic-in", dst), 1.0)]
    if a == b:
        return path
    if spray:
        # Spraying uses every healthy uplink equally, so a leaf's uplinks behave as one pool.
        return path + [(("up", a), 1.0), (("down", b), 1.0)]
    usable = [s for s in range(plan["spines"]) if (a, s) not in failed and (b, s) not in failed]
    for _ in range(QUEUE_PAIRS):
        s = usable[rng.randrange(len(usable))]
        path += [(("up", a, s), 1 / QUEUE_PAIRS), (("down", s, b), 1 / QUEUE_PAIRS)]
    return path


def collective(plan: dict, pattern: str, spray: bool, failed_links: int = 0, seed: int = 7) -> dict:
    """pattern 'ring' is all-reduce (next server, same rail); 'alltoall' samples cyclic shifts across rails."""
    n = plan["gpus"]
    rng = random.Random(seed)
    failed = {(0, s) for s in range(failed_links)}
    capacity: dict = {}
    if spray:
        for leaf in range(plan["leaves"]):
            healthy = plan["spines"] - (failed_links if leaf == 0 else 0)
            capacity[("up", leaf)] = capacity[("down", leaf)] = float(healthy)
    if pattern == "ring":
        shifts = [GPUS_PER_SERVER]
    else:
        shifts = sorted({((n * k) // (SHIFT_SAMPLES + 1) + k) % n or 1 for k in range(1, SHIFT_SAMPLES + 1)})
    step_eff, busiest = [], 0.0
    for shift in shifts:
        load: dict = defaultdict(float)
        for g in range(n):
            for link, share in _path(g, (g + shift) % n, plan, spray, failed, rng):
                load[link] += share
        normal = {k: v / capacity.get(k, 1.0) for k, v in load.items()}
        # The step ends when the most loaded link has drained; that is the smallest max-min fair rate.
        step_eff.append(min(1.0, 1 / max(normal.values())))
        busiest = max([busiest] + [v for k, v in normal.items() if k[0] == "up"])
    eff = len(step_eff) / sum(1 / e for e in step_eff)
    return {"efficiency": round(eff, 3), "worst_step": round(min(step_eff), 3),
            "max_flows_on_uplink": round(busiest, 2)}


def incast(req: Requirement, senders: int, pfc: bool, ecn: bool, duration_us: float = 2000.0) -> dict:
    """N senders into one port. Queue in bytes; ECN slows senders, PFC pauses them, otherwise the buffer drops."""
    ll = lossless(req)
    line = req.nic_gbps * 1000 / 8
    dt = 0.5
    # Same loop time the PFC headroom is sized for.
    delay_steps = max(1, int((2 * req.cable_m * FIBRE_US_PER_M + 1.0) / dt))
    # One port may take at most this much of the shared buffer.
    limit = max(ll["pfc_xoff_kb"] * 1000 + senders * ll["headroom_bytes_per_port"],
                req.buffer_mb * 1e6 / 16) if pfc else req.buffer_mb * 1e6 / 16
    queue = peak = drops = paused_us = 0.0
    factor = 1.0
    paused = False
    history: list[tuple[float, bool]] = [(0.0, False)] * delay_steps
    samples = []
    steps = int(duration_us / dt)
    for i in range(steps):
        seen_queue, seen_pause = history[i % delay_steps]
        offered = 0.0 if seen_pause else senders * line * factor * dt
        queue += offered
        queue -= min(queue, line * dt)
        if queue > limit:
            drops += queue - limit
            queue = limit
        if pfc:
            if queue > ll["pfc_xoff_kb"] * 1000:
                paused = True
            elif queue < ll["pfc_xoff_kb"] * 500:
                paused = False
        if ecn:
            kmin, kmax = ll["ecn_kmin_kb"] * 1000, ll["ecn_kmax_kb"] * 1000
            mark = min(1.0, max(0.0, (seen_queue - kmin) / max(1, kmax - kmin)))
            if mark > 0:
                factor = max(1 / (2 * senders), factor * (1 - 0.06 * mark))
            else:
                factor = min(1.0, factor + 0.001)
        history[i % delay_steps] = (queue, paused)
        paused_us += dt if paused else 0.0
        peak = max(peak, queue)
        if i % (steps // 80) == 0:
            samples.append(round(queue / 1000))
    return {"senders": senders, "pfc": pfc, "ecn": ecn, "peak_queue_kb": round(peak / 1000),
            "dropped_mb": round(drops / 1e6, 2), "paused_pct": round(100 * paused_us / duration_us, 1),
            "queue_kb": samples}
