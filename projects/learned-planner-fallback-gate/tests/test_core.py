import numpy as np

from fallbackgate import pipeline
from fallbackgate.nn import auc, fit_temperature, reliability, sigmoid
from fallbackgate.sim import GOAL, MARGIN, START, classical_plan, make_scenes, plan_clearance, refine


def test_blocked_straight_line_has_negative_clearance():
    scene = np.array([[[0.5, 0.5, 0.1], [0.1, 0.9, 0.05], [0.9, 0.1, 0.05], [0.2, 0.7, 0.05]]])
    assert plan_clearance(((START + GOAL) / 2)[None], scene)[0] < 0


def test_classical_plan_is_collision_free_and_goes_around():
    scene = np.array([[[0.5, 0.5, 0.12], [0.1, 0.9, 0.04], [0.9, 0.1, 0.04], [0.2, 0.8, 0.04]]])
    via, found = classical_plan(scene)
    assert found[0] and plan_clearance(via, scene)[0] >= MARGIN
    assert abs(via[0, 0] - via[0, 1]) > 0.1


def test_refine_never_returns_infeasible_as_ok():
    sc = make_scenes(200, 3)
    via = np.full((200, 2), 0.5)
    out, ok = refine(sc, via)
    assert (plan_clearance(out[ok], sc[ok]) >= MARGIN).all()


def test_temperature_scaling_fixes_overconfidence():
    rng = np.random.default_rng(0)
    logits = rng.normal(0, 6, 4000)
    y = (rng.uniform(size=4000) < sigmoid(logits / 4)).astype(float)
    t = fit_temperature(logits, y)
    assert 3 < t < 5
    assert reliability(sigmoid(logits / t), y)[0] < reliability(sigmoid(logits), y)[0]


def test_auc_perfect_and_chance():
    assert auc(np.array([0.1, 0.2, 0.8, 0.9]), np.array([0, 0, 1, 1])) == 1.0
    assert auc(np.array([0.5, 0.5]), np.array([0, 1])) == 0.5


def test_gate_trades_use_for_safety():
    b = pipeline.build(7)
    lo, hi = pipeline.evaluate(b, "fleet", 0.3), pipeline.evaluate(b, "fleet", 0.9)
    assert hi["policies"][2]["success_rate"] > lo["policies"][2]["success_rate"]
    assert hi["policies"][2]["learned_used"] < lo["policies"][2]["learned_used"]
    assert hi["policies"][1]["success_rate"] == 1.0


def test_gated_beats_learned_only_on_shifted_layout():
    b = pipeline.build(7)
    e = pipeline.evaluate(b, "shifted", 0.8)
    assert e["policies"][2]["success_rate"] > e["policies"][0]["success_rate"] + 0.3
    assert sum(r["n"] for r in e["failure_modes"]) == e["n"]
