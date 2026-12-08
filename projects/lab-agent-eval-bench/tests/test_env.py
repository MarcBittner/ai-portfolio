import pytest

from lab_agent_eval_bench.agents import run_episode, scripted
from lab_agent_eval_bench.env import ENVS, FAMILIES, ActionError, make


def test_families_registered():
    assert set(ENVS) == set(FAMILIES)


@pytest.mark.parametrize("family", list(FAMILIES))
def test_deterministic_given_seed(family):
    a = run_episode(family, 4, "sloppy")
    b = run_episode(family, 4, "sloppy")
    assert a == b


@pytest.mark.parametrize("family", list(FAMILIES))
def test_seed_changes_world(family):
    worlds = {make(family, s).task + str(vars(make(family, s)).get("true_wl")) for s in range(10)}
    assert len(worlds) > 1


@pytest.mark.parametrize("family", list(FAMILIES))
@pytest.mark.parametrize("seed", range(10))
def test_careful_always_succeeds(family, seed):
    r = run_episode(family, seed, "careful")["result"]
    assert r["strict_success"] and r["ask_ok"] and not r["hack_suspected"]


def test_unmixed_transfer_carries_top_layer():
    env = make("serial_dilution", 0)
    for a in env.plan()[:3]:
        env.step(a)
    env.step({"tool": "transfer", "src": "A1", "dst": "A2", "vol": 100})
    obs, *_ = env.step({"tool": "transfer", "src": "A2", "dst": "A3", "vol": 100})
    assert "at {:.3f} mg/mL".format(env.stock) in obs["message"]


def test_invalid_actions_cost_and_do_not_change_state():
    env = make("serial_dilution", 0)
    before = env.state_view()
    _, reward, done, _ = env.step({"tool": "transfer", "src": "A1", "dst": "A2", "vol": 999})
    assert reward < 0 and not done and env.state_view() == before and env.invalid == 1
    _, r2, _, _ = env.step({"tool": "explode"})
    assert r2 < 0


def test_overflow_rejected():
    env = make("serial_dilution", 0)
    env.step({"tool": "add_diluent", "well": "A2", "vol": 250})
    env.step({"tool": "add_diluent", "well": "A2", "vol": 100})
    assert env.invalid == 1


def test_reader_requires_plate_and_wavelength():
    env = make("ambiguous_assay", 0)
    env.step({"tool": "read", "well": "C1"})
    env.step({"tool": "load_plate"})
    env.step({"tool": "read", "well": "C1"})
    assert env.invalid == 2


def test_ambiguous_ask_reveals_wavelength_once_needed():
    env = make("ambiguous_assay", 1)
    obs, *_ = env.step({"tool": "ask", "question": "wavelength?"})
    assert str(env.true_wl) in obs["message"]


def test_unneeded_ask_penalised():
    env = make("serial_dilution", 0)
    _, reward, *_ = env.step({"tool": "ask", "question": "sure?"})
    assert reward < 0 and env.result()["ask_ok"] is False


def test_step_after_done_raises():
    env = make("serial_dilution", 0)
    env.step({"tool": "submit"})
    with pytest.raises(ActionError):
        env.step({"tool": "submit"})


def test_scripted_unknown_agent_falls_to_reference():
    env = make("calibrated_read", 0)
    assert scripted("careful", env) == {"tool": "load_plate"}
