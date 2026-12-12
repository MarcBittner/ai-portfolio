import pytest

from lreb import experiment, stats


def test_wilson_known_value():
    lo, hi = stats.wilson(50, 100)
    assert lo == pytest.approx(0.4038, abs=1e-3) and hi == pytest.approx(0.5962, abs=1e-3)


def test_two_proportion_known_value():
    t = stats.two_proportion(300, 1000, 350, 1000)
    assert t["diff"] == pytest.approx(0.05)
    assert t["z"] == pytest.approx(2.4, abs=0.05)
    assert t["p_value"] == pytest.approx(0.0166, abs=0.002)


def test_n_per_arm_matches_textbook():
    assert 2100 <= stats.n_per_arm(0.30, 0.34) <= 2160


def test_srm():
    assert stats.srm_p_value(5000, 5000) == pytest.approx(1.0)
    assert stats.srm_p_value(5000, 4400) < 0.001
    assert stats.srm_p_value(5050, 4950) > 0.3


def test_assignment_is_stable_and_balanced():
    assert experiment.assign(7) == experiment.assign(7)
    arms = [experiment.assign(i) for i in range(1, 5001)]
    assert abs(arms.count("treatment") - 2500) < 150


def test_scenarios_give_the_intended_verdicts():
    def counts(s):
        out = {}
        for _u, v, j, r in experiment.cohort(s, 12000):
            d = out.setdefault(v, {"n": 0, "joined_d1": 0, "returned_w2": 0})
            d["n"] += 1
            d["joined_d1"] += j
            d["returned_w2"] += r
        return out

    assert experiment.readout(counts("lift"))["verdict"].startswith("ship")
    assert experiment.readout(counts("aa"))["verdict"].startswith("no detectable")
    srm = experiment.readout(counts("srm"))
    assert not srm["srm_ok"] and srm["verdict"].startswith("do not read")


def test_eval_gates_pass():
    r = experiment.evaluate()
    assert r["fp_pass"] and r["power_pass"] and r["srm_pass"]
