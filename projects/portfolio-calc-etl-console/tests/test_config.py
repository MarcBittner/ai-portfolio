import pytest

from etlcalc import config


def test_shipped_config_is_valid():
    assert config.load()["name"] == "monthly-rebalance"


def test_cap_that_cannot_reach_100_percent_is_rejected():
    with pytest.raises(ValueError, match="cannot sum"):
        config.with_overrides(config.load(), {"engine": {"max_weight": 0.01}})


def test_unknown_check_is_rejected():
    cfg = config.load()
    cfg["checks"] = ["weights_sum_to_one", "made_up"]
    with pytest.raises(ValueError, match="unknown checks"):
        config.validate(cfg)


def test_missing_section_is_rejected():
    with pytest.raises(ValueError, match="missing section"):
        config.validate({"universe": {}})
