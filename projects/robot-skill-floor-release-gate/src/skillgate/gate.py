"""Floor trials, the release bar, and what the next round of data costs. Every number here is invented."""
import math
import random
from functools import lru_cache

from . import sim

TRIALS = 60
LATENCY_BUDGET_MS = 30
POWER_BUDGET_W = 25
TELEOP_HOURS, TELEOP_RATE = 40, 85
GPU_HOURS, GPU_RATE = 120, 2.5

CONDITIONS = {
    "standard": {"name": "Standard tote", "note": "8 kg, clean joints", "mass": 8.0, "friction": 6.0, "extra_delay": 0},
    "heavy": {"name": "Heavy tote", "note": "14 kg, the top of the rating", "mass": 14.0, "friction": 7.0, "extra_delay": 0},
    "stiff": {"name": "Stiff joints", "note": "cold dock in winter", "mass": 8.0, "friction": 17.0, "extra_delay": 0},
    "light": {"name": "Light tote", "note": "3 kg, worn low-friction joint", "mass": 3.0, "friction": 2.0, "extra_delay": 0},
    "busy": {"name": "Busy station", "note": "other work on the robot's computer", "mass": 8.0, "friction": 6.0, "extra_delay": 40},
}

MODELS = {
    "full": {"name": "Full model", "latency_ms": 44, "watts": 38, "noise_m": 0.002},
    "compressed": {"name": "Compressed model (8-bit)", "latency_ms": 18, "watts": 17, "noise_m": 0.004},
}


def compute(model):
    m = MODELS[model]
    hot = m["watts"] > POWER_BUDGET_W
    latency = round(m["latency_ms"] * (1.6 if hot else 1))
    return {"name": m["name"], "latency_ms": latency, "watts": m["watts"], "throttled": hot,
            "latency_ok": latency <= LATENCY_BUDGET_MS, "noise_m": m["noise_m"]}


def _measured(cid, n=20):
    """Teleoperated runs of one condition show its real spread of load, joint drag and delay."""
    c, rng = CONDITIONS[cid], random.Random("teleop-" + cid)
    return [(round(c["mass"] * rng.uniform(0.9, 1.1), 2), round(c["friction"] * rng.uniform(0.8, 1.2), 2),
             20 + c["extra_delay"] + rng.choice((-10, 0, 10))) for _ in range(n)]


def training_worlds(training, collected):
    rng = random.Random(7)
    if training == "nominal":
        worlds = [(8.0, 6.0, 10)] * 12
    else:
        worlds = [(round(rng.uniform(6, 10), 2), round(rng.uniform(4, 9), 2), rng.choice((10, 20, 30))) for _ in range(30)]
    for cid in sorted(collected):
        worlds += _measured(cid)
    return tuple(worlds)


def wilson_low(ok, n, z=1.96):
    p = ok / n
    d = 1 + z * z / n
    return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / d


@lru_cache(maxsize=1024)
def trials(gains, cid, latency_ms, noise_m):
    c = CONDITIONS[cid]
    rng = random.Random("floor-" + cid)
    ok = fast = 0
    for n in range(TRIALS):
        placed, too_fast, _ = sim.episode(gains, c["mass"] * rng.uniform(0.9, 1.1), c["friction"] * rng.uniform(0.8, 1.2),
                                          latency_ms + c["extra_delay"] + rng.choice((-10, 0, 10)), noise_m, 1000 + n)
        ok += placed and not too_fast
        fast += too_fast
    return ok, fast


def evaluate(training, model, collected, bar):
    collected = sorted(set(collected))
    worlds = training_worlds(training, collected)
    gains, sim_ok = sim.train(worlds)
    chip = compute(model)
    rows = []
    for cid, c in CONDITIONS.items():
        ok, fast = trials(gains, cid, chip["latency_ms"], chip["noise_m"])
        low = wilson_low(ok, TRIALS)
        rows.append({"id": cid, "name": c["name"], "note": c["note"], "ok": ok, "trials": TRIALS, "too_fast": fast,
                     "rate": round(100 * ok / TRIALS), "low": math.floor(100 * low), "passed": low * 100 >= bar and not fast,
                     "collected": cid in collected})
    reasons = [f"{r['name']}: {r['ok']} of {r['trials']} placed, proven rate {r['low']}% is under {bar}%" for r in rows if r["low"] < bar]
    reasons += [f"{r['name']}: the arm moved over {sim.SPEED_LIMIT} m/s in {r['too_fast']} trials" for r in rows if r["too_fast"]]
    if not chip["latency_ok"]:
        reasons.append(f"On-robot latency {chip['latency_ms']} ms is over the {LATENCY_BUDGET_MS} ms budget")
    failing = [r for r in rows if not r["passed"] and not r["collected"]]
    weakest = min(failing, key=lambda r: (r["low"], -r["too_fast"]))["id"] if failing else None
    teleop = len(collected) * TELEOP_HOURS
    gpu = (len(collected) + (training == "randomized")) * GPU_HOURS
    result = {"ship": not reasons, "reasons": reasons, "rows": rows, "compute": chip, "weakest": weakest,
              "sim_rate": round(100 * sim_ok / len(worlds)), "floor_rate": round(100 * sum(r["ok"] for r in rows) / (TRIALS * len(rows))),
              "policy": {"move_seconds": gains[0], "stiffness": gains[1], "damping": gains[2], "integral": gains[3]},
              "spend": {"teleop_hours": teleop, "gpu_hours": gpu, "dollars": round(teleop * TELEOP_RATE + gpu * GPU_RATE)}}
    result["note"] = note(training, result, collected, bar)
    return result


def note(training, r, collected, bar):
    lines = [f"Skill: place a tote. Decision: {'SHIP' if r['ship'] else 'HOLD'} (bar {bar}% proven per condition, no over-speed, {LATENCY_BUDGET_MS} ms).",
             f"Policy: {'varied' if training == 'randomized' else 'single-setting'} simulation, {r['compute']['name']}, {r['compute']['latency_ms']} ms.",
             f"Simulation {r['sim_rate']}%, floor trials {r['floor_rate']}%."]
    lines += [f"- {x}" for x in r["reasons"]]
    if collected:
        lines.append("Teleoperation data added for: " + ", ".join(CONDITIONS[c]["name"] for c in collected) + ".")
    lines.append(f"Spent: {r['spend']['teleop_hours']} teleoperation hours, {r['spend']['gpu_hours']} GPU hours, ${r['spend']['dollars']:,}.")
    return "\n".join(lines)
