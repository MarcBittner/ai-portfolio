from aws_design_tradeoff_planner import core
from aws_design_tradeoff_planner.evaluate import run


def _plan(sample):
    brief = next(s["brief"] for s in core.SAMPLES if s["id"] == sample)
    req, _ = core.merge(core.parse_brief(brief))
    return req, core.plan(req)


def test_support_sample_recommends_a_second_region():
    req, result = _plan("support")
    assert req["region_survival"] and req["rpo_min"] == 1
    assert result["verdict"] == "recommend"
    assert result["designs"][0]["id"] == "warm_standby"
    assert not result["designs"][0]["failed"]


def test_startup_sample_stays_in_one_region():
    _, result = _plan("startup")
    assert result["verdict"] == "recommend"
    assert result["designs"][0]["id"] in ("serverless", "containers")
    assert result["designs"][0]["monthly_usd"] <= 1500


def test_unsound_sample_pushes_back_with_reasons():
    _, result = _plan("unsound")
    assert result["verdict"] == "push back"
    assert result["pushback"]
    assert result["designs"][0]["id"] != result["designs"][1]["id"]


def test_compliance_adds_cost():
    base, _ = core.merge({})
    pci, _ = core.merge({"compliance": ["PCI"]})
    assert core.build("containers", pci)["monthly_usd"] > core.build("containers", base)["monthly_usd"]


def test_model_value_is_kept_only_when_written_in_the_brief():
    req, source = core.merge({}, {"peak_rps": 750, "engineers": 9}, "about 750 hits at the busiest second")
    assert (req["peak_rps"], source["peak_rps"]) == (750, "model")
    assert source["engineers"] == "assumed"


def test_invented_number_is_caught():
    assert core.verify_numbers("It costs $9,999 a month.", "It costs $1,200 a month.") == ["9999"]
    assert core.verify_numbers("It costs $1,200.", "It costs $1,200 a month.") == []


def test_labelled_briefs():
    assert all(r["read_ok"] and r["verdict_ok"] for r in run()["rows"])
