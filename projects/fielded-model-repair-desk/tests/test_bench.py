"""Real repairs on real pixels: the fault decides which one passes."""
import numpy as np
import pytest

from repairdesk import sites
from repairdesk.bench import water_level
from repairdesk.chips import HOME, Conditions, draw
from repairdesk.sites import SITES, bake_off, label_plan, next_batch


def decision(key, rounds):
    return bake_off(SITES[key], rounds, 0.8, 0.02)["decision"]


def status(key, rounds, repair, **kw):
    limits = {"floor": 0.8, "home_tol": 0.02, **kw}
    return next(r for r in bake_off(SITES[key], rounds, **limits)["repairs"] if r["repair"] == repair)


def test_the_loud_alarm_is_harmless_and_the_quiet_one_is_not():
    loud, quiet = (sites.look(SITES[k], 0.8, 0.02) for k in ("marrow", "dunn"))
    assert loud["monitor"]["alarm"] == "loud" and loud["now"]["status"] == "pass"
    assert quiet["monitor"]["alarm"] == "quiet" and quiet["now"]["status"] == "fail"
    assert quiet["monitor"]["confidence"] > 0.9


@pytest.mark.parametrize("key,rounds,action,repair", [
    ("marrow", 1, "ship", "leave"), ("gull", 1, "ship", "leave"),
    ("kettle", 1, "ship", "feed"),
    ("sable", 1, "label", None), ("sable", 2, "ship", "mix"),
    ("dunn", 1, "label", None), ("dunn", 2, "label", None), ("dunn", 3, "ship", "retrain"),
    ("fallow", 1, "pull", None),
])
def test_each_fault_gets_its_own_repair(key, rounds, action, repair):
    d = decision(key, rounds)
    assert (d["action"], d["repair"]) == (action, repair)


def test_the_floor_changes_the_advice():
    assert status("kettle", 1, "feed", floor=0.8)["status"] == "pass"
    assert status("kettle", 1, "feed", floor=0.95)["status"] != "pass"


def test_fine_tuning_is_blocked_then_fails_when_the_camera_is_repaired_and_the_original_returns():
    tune = status("kettle", 1, "tune")
    assert tune["status"] == "blocked" and tune["home_loss"] > 0.1
    after = next_batch(SITES["kettle"], "tune", 1, 0.8)
    assert after["outcome"] == "rolled_back"
    assert after["shipped"]["state"] == "broken" and after["original"]["state"] == "held"


def test_the_feed_correction_survives_the_camera_repair():
    assert next_batch(SITES["kettle"], "feed", 1, 0.8)["outcome"] == "held"


def test_a_pulled_model_comes_back_when_the_fog_lifts():
    assert next_batch(SITES["fallow"], None, 1, 0.8)["outcome"] == "restored"


def test_a_wrong_repair_at_a_changed_scene_is_rolled_back_and_the_feed_goes_to_people():
    assert next_batch(SITES["dunn"], "feed", 1, 0.8)["outcome"] == "rolled_back_off"


def test_proof_labels_never_teach():
    for rounds in (1, 2, 3, 4):
        proof, teach = label_plan(5, rounds)
        assert (len(proof), len(teach)) == (120 * rounds, 40 * rounds)
        assert not set(proof) & set(teach) and len(set(proof)) == len(proof)
    first, _ = label_plan(5, 1)
    assert set(first) <= set(label_plan(5, 3)[0])


def test_repairs_cannot_peek_at_labels_nobody_bought(monkeypatch):
    b = sites.base()
    x, y = sites.batch(SITES["kettle"].now, 102)
    proof, teach = label_plan(102, 1)
    hidden = np.full_like(y, -1)
    hidden[proof], hidden[teach] = y[proof], y[teach]
    for repair in ("feed", "retrain"):
        assert sites.attempt(b, repair, x, y, proof, teach)[0] == sites.attempt(b, repair, x, hidden, proof, teach)[0]


def test_gain_and_offset_are_undone_and_a_new_class_mix_is_not_mistaken_for_them():
    b = sites.base()
    x, _ = draw(600, 9)
    np.testing.assert_allclose(b.correct_feed(0.5 * x + 0.2), b.correct_feed(x), atol=1e-4)
    fishing, _ = draw(1500, 9, Conditions(mix=(0.04, 0.03, 0.85, 0.08)))
    home, _ = draw(1500, 9, HOME)
    assert water_level(fishing)[1] == pytest.approx(water_level(home)[1], rel=0.03)
