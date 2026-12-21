from modelserve import model

D = {"mol_weight": 300, "logp": 2, "hbd": 2, "hba": 4, "tpsa": 60}


def test_v2_interval_brackets_point():
    r = model.predict("2", D)
    assert r["interval"]["low"] < r["log_s"] < r["interval"]["high"]
    assert "interval" not in model.predict("1", D)


def test_higher_logp_is_less_soluble():
    assert model.predict("2", {**D, "logp": 5})["log_s"] < model.predict("2", D)["log_s"]
