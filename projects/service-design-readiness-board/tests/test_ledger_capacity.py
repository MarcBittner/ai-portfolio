import pytest

from sdrb import capacity, ledger


def test_sample_decision_accepted_and_ranked():
    r = ledger.assess(ledger.SAMPLE)
    assert r["accepted"] and r["chosen"] == "Shard by account id"
    assert r["ranked"][0]["name"] == "Shard by account id" and r["note"] == ""


def test_rejects_missing_reason_owner_and_options():
    d = {**ledger.SAMPLE, "owner": "", "options": ledger.SAMPLE["options"][:1]}
    errs = ledger.validate(d)
    assert "an owner is required" in errs and "at least two options are needed" in errs


def test_rejected_option_needs_reason():
    opts = [dict(o) for o in ledger.SAMPLE["options"]]
    opts[0]["rejected_because"] = ""
    assert any("why 'Single primary" in e for e in ledger.validate({**ledger.SAMPLE, "options": opts}))


def test_owner_must_be_on_team():
    assert ledger.validate({**ledger.SAMPLE, "owner": "Stranger"}, ledger.TEAM) == [
        "the owner must be an engineer on the team"
    ]


def test_chosen_not_top_scorer_is_flagged():
    r = ledger.assess(
        {
            **ledger.SAMPLE,
            "chosen": "Single primary, bigger instance",
            "options": [{**o, "rejected_because": "Some real reason here"} for o in ledger.SAMPLE["options"]],
        }
    )
    assert "scores higher" in r["note"] and r["mitigation_required"]


def test_score_range_enforced():
    opts = [dict(o) for o in ledger.SAMPLE["options"]]
    opts[1]["scores"] = {**opts[1]["scores"], "cost": 6}
    assert any("1 to 5" in e for e in ledger.validate({**ledger.SAMPLE, "options": opts}))


def test_capacity_sizing():
    r = capacity.model(800, 0.3, 120, 400, 70, 310)
    assert r["service_nodes"] == 12 and r["db_shards"] == 1 and r["write_rps"] == 240.0
    assert r["monthly_cost"] == 1150.0
    assert capacity.model(800, 0.3, 120, 400, 70, 310, growth=3)["db_shards"] == 3


def test_capacity_rejects_bad_input():
    with pytest.raises(ValueError):
        capacity.model(0, 0.3, 120, 400, 70, 310)
    with pytest.raises(ValueError):
        capacity.model(10, 1.5, 120, 400, 70, 310)
