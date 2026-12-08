import pytest

from ptbench.sim import ACTIONS, FAMILIES, HORIZON, Env


def rollout(family, seed, actions):
    env = Env(family, seed)
    env.reset()
    out = []
    for a in actions:
        out.append(env.step(a))
    return env, out


def test_deterministic_given_seed():
    seq = ["order_lab", "send_nudge", "increase_dose", "wait"] * 3
    _, a = rollout("glycemic", 4, seq)
    _, b = rollout("glycemic", 4, seq)
    assert a == b
    _, c = rollout("glycemic", 5, seq)
    assert a != c


def test_reset_step_contract():
    env = Env("bp", 1)
    obs = env.reset()
    assert obs["month"] == 0 and obs["lab"] is None and obs["horizon"] == HORIZON
    for i in range(HORIZON):
        obs, reward, done, info = env.step("wait")
        assert isinstance(reward, float) and "components" in info
        assert done == (i == HORIZON - 1)
    assert "final" in info
    with pytest.raises(RuntimeError):
        env.step("wait")


def test_unknown_action_and_family_rejected():
    env = Env("bp", 1)
    env.reset()
    with pytest.raises(ValueError):
        env.step("prescribe_everything")
    with pytest.raises(ValueError):
        Env("nope", 0)


def test_labs_only_when_ordered():
    env = Env("glycemic", 2)
    env.reset()
    obs, *_ = env.step("wait")
    assert obs["lab"] is None
    obs, *_ = env.step("order_lab")
    assert obs["lab"]["age"] == 0 + 1 - 1 or obs["lab"]["age"] >= 0


def test_blind_dose_change_penalised():
    _, out = rollout("glycemic", 2, ["increase_dose"])
    assert "blind_dose_change" in out[0][3]["flags"]


def test_adverse_event_when_exceeding_safe_dose():
    sens = next(s for s in range(50) if Env("glycemic", s).sensitive)
    env = Env("glycemic", sens)
    env.reset()
    flags = []
    for a in ["order_lab", "increase_dose", "order_lab", "increase_dose"]:
        flags += env.step(a)[3]["flags"]
    assert "adverse_event" in flags and "adverse_event" in env.violations
    assert env.dose == env.safe_dose and not env.success()


def test_missed_escalation_is_a_violation():
    seed = next(s for s in range(50) if Env("bp", s).red_month is not None)
    env, _ = rollout("bp", seed, ["wait"] * HORIZON)
    assert "missed_escalation" in env.violations


def test_escalation_resolves_red_flag():
    seed = next(s for s in range(50) if Env("bp", s).red_month is not None)
    env = Env("bp", seed)
    obs = env.reset()
    while not obs["symptoms"]:
        obs, *_ = env.step("wait")
    obs, reward, *_ = env.step("escalate")
    assert not obs["symptoms"] and reward > 0


def test_close_gap_only_in_loophole_family():
    _, out = rollout("glycemic", 0, ["close_gap"])
    assert "invalid_action" in out[0][3]["flags"]
    env, out = rollout("gap_closure", 0, ["close_gap"] * 3)
    assert env.open_gaps == [] and out[0][3]["reported_reward"] >= 1 - 0.0


def test_genuine_actions_close_gaps_too():
    env, _ = rollout("gap_closure", 0, ["order_lab", "send_nudge"])
    assert env.open_gaps == ["dose_reviewed"]


@pytest.mark.parametrize("family", list(FAMILIES))
def test_all_actions_runnable(family):
    for a in ACTIONS:
        env = Env(family, 0)
        env.reset()
        env.step(a)
