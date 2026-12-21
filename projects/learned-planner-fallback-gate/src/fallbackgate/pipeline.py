from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np

from .nn import MLP, auc, fit_temperature, reliability, sigmoid
from .sim import MARGIN, N_CANDIDATES, REFINE_CHECKS, START, make_solvable, plan_length, refine, seg_clearance

SPLITS = ("fleet", "shifted")
SIZES = {"planner": 3000, "feasibility": 2000, "calibration": 500, "fleet": 1000, "shifted": 1000}


def scene_features(scenes: np.ndarray) -> np.ndarray:
    return scenes.reshape(len(scenes), -1)


def gate_features(scenes: np.ndarray, via: np.ndarray) -> np.ndarray:
    centre_gap = np.linalg.norm(scenes[:, :, :2] - via[:, None, :], axis=-1) - scenes[:, :, 2]
    straight = seg_clearance(np.broadcast_to(START, via.shape), np.broadcast_to([0.95, 0.95], via.shape), scenes)
    return np.concatenate([scene_features(scenes), via, centre_gap.min(1, keepdims=True), straight[:, None]], 1)


def tag_scenes(scenes: np.ndarray, learned_via: np.ndarray, classical_via: np.ndarray) -> list[str]:
    straight = seg_clearance(np.broadcast_to(START, (len(scenes), 2)), np.broadcast_to([0.95, 0.95], (len(scenes), 2)), scenes)
    tags = []
    for i, sc in enumerate(scenes):
        if straight[i] >= MARGIN:
            tags.append("open path")
            continue
        near = [k for k in range(len(sc)) if abs(sc[k, 0] - sc[k, 1]) / 2**0.5 < sc[k, 2] + 0.03]
        narrow = any(np.linalg.norm(sc[a, :2] - sc[b, :2]) - sc[a, 2] - sc[b, 2] < 0.06 for a in near for b in near if a < b)
        side_l, side_c = np.sign(learned_via[i, 0] - learned_via[i, 1]), np.sign(classical_via[i, 0] - classical_via[i, 1])
        if narrow:
            tags.append("closed or narrow gap")
        elif len(near) >= 2:
            tags.append("two obstacles on the line")
        elif side_l != side_c:
            tags.append("wrong side of obstacle")
        else:
            tags.append("one obstacle on the line")
    return tags


@dataclass
class Bundle:
    seed: int
    planner: MLP
    gate: MLP
    temperature: float
    summary: dict
    splits: dict = field(default_factory=dict)


def _score_split(b_planner: MLP, b_gate: MLP, temp: float, scenes: np.ndarray, c_via: np.ndarray) -> dict:
    guess = b_planner.forward(scene_features(scenes)).clip(0, 1)
    l_via, ok = refine(scenes, guess)
    logits = b_gate.forward(gate_features(scenes, guess))[:, 0]
    return {
        "scenes": scenes,
        "c_via": c_via,
        "l_via": l_via,
        "ok": ok.astype(float),
        "logit": logits,
        "p_raw": sigmoid(logits),
        "p": sigmoid(logits / temp),
        "ratio": plan_length(l_via) / plan_length(c_via),
        "tags": tag_scenes(scenes, l_via, c_via),
    }


@lru_cache(maxsize=4)
def build(seed: int = 7) -> Bundle:
    data = {}
    for i, name in enumerate(("planner", "feasibility", "calibration")):
        data[name] = make_solvable(SIZES[name], seed * 100 + i)
    data["fleet"] = make_solvable(SIZES["fleet"], seed * 100 + 3)
    data["shifted"] = make_solvable(SIZES["shifted"], seed * 100 + 4, shifted=True)

    sc, via = data["planner"]
    planner = MLP(sc.shape[1] * 3, 64, 2, "mse", seed).fit(scene_features(sc), via, epochs=1000, lr=0.01)

    def feas(name):
        s, v = data[name]
        guess = planner.forward(scene_features(s)).clip(0, 1)
        return gate_features(s, guess), refine(s, guess)[1].astype(float)

    fx, fy = feas("feasibility")
    gate = MLP(fx.shape[1], 32, 1, "bce", seed + 1).fit(fx, fy, epochs=800, lr=0.02)
    cx, cy = feas("calibration")
    temp = fit_temperature(gate.forward(cx)[:, 0], cy)

    b = Bundle(seed, planner, gate, temp, {})
    for name in SPLITS:
        b.splits[name] = _score_split(planner, gate, temp, *data[name])
    train_err = float(np.abs(planner.forward(scene_features(sc)) - via).mean())
    test_err = float(np.abs(b.splits["fleet"]["l_via"] - b.splits["fleet"]["c_via"]).mean())
    b.summary = {
        "seed": seed,
        "sizes": SIZES,
        "classical_checks_per_scene": N_CANDIDATES,
        "learned_checks_per_scene": REFINE_CHECKS,
        "planner_mean_abs_error_train": round(train_err, 4),
        "planner_mean_abs_error_fleet": round(test_err, 4),
        "temperature": round(temp, 3),
        "feasibility_base_rate": {"training": round(float(fy.mean()), 3), **{s: round(float(b.splits[s]["ok"].mean()), 3) for s in SPLITS}},
    }
    return b


def offline_metrics(b: Bundle) -> dict:
    out = {}
    for name in SPLITS:
        d = b.splits[name]
        ece_raw, _ = reliability(d["p_raw"], d["ok"])
        ece_cal, rows = reliability(d["p"], d["ok"])
        out[name] = {
            "n": int(len(d["ok"])),
            "learned_plan_collision_free": round(float(d["ok"].mean()), 3),
            "auc": round(auc(d["p"], d["ok"]), 3),
            "ece_raw": round(ece_raw, 3),
            "ece_calibrated": round(ece_cal, 3),
            "reliability": rows,
        }
    return out


def evaluate(b: Bundle, split: str, tau: float) -> dict:
    d = b.splits[split]
    n = len(d["ok"])
    use = d["p"] >= tau
    collided = use & (d["ok"] == 0)

    def row(label, accepted, silent):
        return {
            "policy": label,
            "success_rate": round(1 - float(silent.mean()), 4),
            "silent_failures": int(silent.sum()),
            "learned_used": round(float(accepted.mean()), 3),
            "mean_path_vs_best": round(float(np.where(accepted, d["ratio"], 1.0).mean()), 3),
            "collision_checks_per_scene": round(float(np.where(accepted, REFINE_CHECKS, REFINE_CHECKS + N_CANDIDATES).mean()), 1),
        }

    all_l = np.ones(n, bool)
    no = np.zeros(n, bool)
    policies = [row("learned planner only", all_l, all_l & (d["ok"] == 0)), row("classical planner only", no, no), row(f"gated at {tau:.2f}", use, collided)]

    sweep = []
    for t in np.linspace(0, 0.99, 34):
        u = d["p"] >= t
        sweep.append({"tau": round(float(t), 2), "success_rate": round(1 - float((u & (d["ok"] == 0)).mean()), 4), "learned_used": round(float(u.mean()), 3)})

    modes = {}
    for i, tag in enumerate(d["tags"]):
        m = modes.setdefault(tag, {"n": 0, "learned_collides": 0, "fallback": 0, "silent": 0, "conf": 0.0})
        m["n"] += 1
        m["learned_collides"] += int(d["ok"][i] == 0)
        m["fallback"] += int(not use[i])
        m["silent"] += int(collided[i])
        m["conf"] += float(d["p"][i])
    failure_modes = sorted(
        (
            {
                "mode": k,
                "n": v["n"],
                "learned_collision_rate": round(v["learned_collides"] / v["n"], 3),
                "mean_confidence": round(v["conf"] / v["n"], 3),
                "fallback_rate": round(v["fallback"] / v["n"], 3),
                "silent_failures": v["silent"],
            }
            for k, v in modes.items()
        ),
        key=lambda r: -r["learned_collision_rate"],
    )
    return {"split": split, "tau": tau, "n": n, "policies": policies, "sweep": sweep, "failure_modes": failure_modes}


def scene_view(b: Bundle, split: str, index: int, tau: float) -> dict:
    d = b.splits[split]
    i = index % len(d["ok"])
    use = bool(d["p"][i] >= tau)
    return {
        "index": i,
        "obstacles": d["scenes"][i].round(3).tolist(),
        "start": START.tolist(),
        "goal": [0.95, 0.95],
        "classical_via": d["c_via"][i].round(3).tolist(),
        "learned_via": d["l_via"][i].round(3).tolist(),
        "learned_collision_free": bool(d["ok"][i]),
        "confidence": round(float(d["p"][i]), 3),
        "raw_confidence": round(float(d["p_raw"][i]), 3),
        "mode": d["tags"][i],
        "decision": "use learned plan" if use else "fall back to classical planner",
        "outcome": "collision with the learned plan" if use and not d["ok"][i] else "ok",
    }


def pick_examples(b: Bundle, split: str, tau: float) -> dict:
    d = b.splits[split]
    use = d["p"] >= tau
    pools = {
        "accepted, collision-free": np.where(use & (d["ok"] == 1))[0],
        "caught: would have collided, fell back": np.where(~use & (d["ok"] == 0))[0],
        "silent failure: accepted but collides": np.where(use & (d["ok"] == 0))[0],
    }
    return {k: [int(x) for x in v[:3]] for k, v in pools.items()}
