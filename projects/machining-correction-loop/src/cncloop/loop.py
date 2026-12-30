"""The correction loop on a simulated machine. Every number is computed here; a person only chooses what happens to a proposal."""
import math
import random

from . import gcode

CHANNELS = {
    "size": {"name": "Bore diameter", "offset": "cutter wear offset D1", "tol": 0.025},
    "depth": {"name": "Bore depth", "offset": "tool length offset H1", "tol": 0.030},
    "x": {"name": "Hole pattern X", "offset": "work offset G54 X", "tol": 0.030},
    "y": {"name": "Hole pattern Y", "offset": "work offset G54 Y", "tol": 0.030},
}
SCENARIOS = {
    "wear": "End mill wearing faster than the textbook rate",
    "warmup": "Cold machine warming up",
    "bump": "Fixture knocked at part 9",
    "chip": "Chip on the probe tip at part 6",
}
NOISE = 0.007
JUMP = 0.030
RECHECK = 0.025
# assumed loss of bore diameter per metre of cutting, mm; with the sample program's path this is about 0.0019 mm a part
WEAR_PER_M = 0.0094
PATH_M = gcode.read(gcode.ABSOLUTE)["cutting_mm"]["T1"] / 1000


def physics(channel, n):
    """What cutting length and a thermal curve predict before anything is measured."""
    if channel == "size":
        return -WEAR_PER_M * PATH_M * n
    if channel == "depth":
        return 0.040 * (1 - math.exp(-n / 12))
    return 0.0


def disturbance(scenario, channel, n):
    """What the simulated machine really does; the loop never reads this."""
    value = physics(channel, n) * (0.5 if channel == "depth" else 1.0)
    if scenario in ("wear", "chip") and channel == "size":
        value = 1.45 * physics(channel, n)
    if scenario == "warmup" and channel == "depth":
        value = 1.6 * physics(channel, n)
    if scenario == "bump" and n >= 9:
        value += {"x": 0.060, "y": -0.040}.get(channel, 0.0)
    return value


def probe(scenario, channel, n, correction, reading=1):
    noise = random.Random(f"{scenario}|{channel}|{n}|{reading}").gauss(0, NOISE)
    chip = -0.085 if scenario == "chip" and n == 6 and channel == "size" and reading == 1 else 0.0
    return disturbance(scenario, channel, n) + correction + noise + chip


class Learner:
    """Smoothed level and trend of the part of the error that physics did not predict."""

    def __init__(self):
        self.level = self.trend = 0.0
        self.seen = 0

    def surprise(self, residual):
        return residual - (self.level + self.trend) if self.seen else residual

    def update(self, residual):
        innovation = self.surprise(residual)
        if not self.seen or abs(innovation) > JUMP:
            self.level, self.trend = residual, 0.0
        else:
            self.level += self.trend + 0.35 * innovation
            self.trend += 0.06 * innovation
        self.seen += 1


class State:
    def __init__(self, scenario):
        self.scenario = scenario
        self.n = 1
        self.correction = dict.fromkeys(CHANNELS, 0.0)
        self.learners = {c: Learner() for c in CHANNELS}

    def look(self):
        rows, held = [], False
        for key, info in CHANNELS.items():
            used = self.correction[key]
            first = probe(self.scenario, key, self.n, used)
            second = probe(self.scenario, key, self.n, used, 2)
            residual = first - used - physics(key, self.n)
            learner = self.learners[key]
            jumped = abs(learner.surprise(residual)) > JUMP
            disagrees = abs(first - second) > RECHECK
            trial = Learner()
            trial.level, trial.trend, trial.seen = learner.level, learner.trend, learner.seen
            trial.update(residual)
            predicted = physics(key, self.n + 1) + trial.level + trial.trend
            reason = ""
            if jumped:
                reason = f"{info['name']} moved {learner.surprise(residual):+.3f} mm from what was expected."
                reason += " A second reading disagrees: look at the probe." if disagrees else " A second reading agrees: it looks real."
            held = held or jumped
            rows.append(
                {
                    "channel": key,
                    "name": info["name"],
                    "offset": info["offset"],
                    "tolerance_mm": info["tol"],
                    "error_mm": round(first, 4),
                    "second_reading_mm": round(second, 4),
                    "in_tolerance": abs(first) <= info["tol"],
                    "correction_in_use_mm": round(used, 4),
                    "physics_next_mm": round(physics(key, self.n + 1), 4),
                    "learned_next_mm": round(trial.level + trial.trend, 4),
                    "proposed_correction_mm": round(-predicted, 4),
                    "change_mm": round(-predicted - used, 4),
                    "hold_reason": reason,
                    "disagrees": disagrees,
                }
            )
        suggested = "discard" if any(r["disagrees"] and r["hold_reason"] for r in rows) else "approve"
        return {"part": self.n, "held": held, "suggested": suggested, "readings": rows}

    def decide(self, action):
        seen = self.look()
        if action != "discard":
            for row in seen["readings"]:
                key = row["channel"]
                first = probe(self.scenario, key, self.n, self.correction[key])
                self.learners[key].update(first - self.correction[key] - physics(key, self.n))
                if action == "approve":
                    learner = self.learners[key]
                    self.correction[key] = -(physics(key, self.n + 1) + learner.level + learner.trend)
        self.n += 1
        return seen


def cycle(scenario, history):
    state, log = State(scenario), []
    for decision in history:
        seen = state.decide(decision["action"])
        note = decision.get("note", "").strip()
        if decision["action"] == "approve" and seen["held"] and not note:
            raise ValueError(f"note: part {seen['part']} was held, so approving it needs a reason.")
        log.append(
            {
                "part": seen["part"],
                "action": decision["action"],
                "held": seen["held"],
                "note": note,
                "machine": "mill-2",
                "material": "6061 aluminium",
                "errors_mm": {r["channel"]: r["error_mm"] for r in seen["readings"]},
                "good_part": all(r["in_tolerance"] for r in seen["readings"]),
                "correction_after_mm": {k: round(v, 4) for k, v in state.correction.items()},
            }
        )
    return {**state.look(), "log": log}


def simulate(scenario, method, parts):
    state = State(scenario)
    bad, share, holds = 0, 0.0, 0
    for _ in range(parts):
        seen = state.look()
        # scored on the machine's true error, so a dirty probe cannot make a part good or bad
        true = {k: disturbance(scenario, k, state.n) + state.correction[k] for k in CHANNELS}
        true = {k: v + random.Random(f"{scenario}|cut|{k}|{state.n}").gauss(0, NOISE / 2) for k, v in true.items()}
        bad += any(abs(v) > CHANNELS[k]["tol"] for k, v in true.items())
        share += sum(abs(v) / CHANNELS[k]["tol"] for k, v in true.items()) / len(true)
        if method == "none":
            state.n += 1
            continue
        holds += seen["held"]
        action = seen["suggested"]
        used = dict(state.correction)
        state.decide(action)
        if method == "last" and action == "approve":
            for row in seen["readings"]:
                key = row["channel"]
                state.correction[key] = used[key] - probe(scenario, key, state.n - 1, used[key])
    return {"bad_parts": bad, "average_error_percent_of_tolerance": round(100 * share / parts), "holds": holds}


METHODS = {"none": "No correction", "last": "Cancel the last error", "learned": "Physics plus what was learned"}


def compare(parts):
    rows = [{"scenario": name, "results": {m: simulate(s, m, parts) for m in METHODS}} for s, name in SCENARIOS.items()]
    return {"parts": parts, "methods": METHODS, "rows": rows}
