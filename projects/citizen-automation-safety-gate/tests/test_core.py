import pytest

from automation_gate import evalrun, rules, samples, sim, validate


def verdict(code):
    return rules.check(code)["verdict"]


@pytest.mark.parametrize("sid,expected", [
    ("weekly-digest", "SHIP"), ("listing-sms", "ENGINEER_REVIEW"), ("referral-refund", "ENGINEER_REVIEW"),
    ("deals-to-sheet", "BLOCK"), ("closed-deal-ping", "BLOCK"),
])
def test_sample_verdicts(sid, expected):
    assert verdict(samples.BY_ID[sid]["code"]) == expected


def test_every_stored_fix_passes_the_gate():
    for s in samples.SAMPLES:
        if s["fix"]:
            assert verdict(s["fix"]) == "SHIP", s["id"]


def test_secret_value_is_redacted():
    f = rules.check(samples.BY_ID["closed-deal-ping"]["code"])["findings"][0]
    assert f["rule"] == "hardcoded_secret" and "4821" not in str(f)


def test_rehearsal_numbers_for_listing_sms():
    s = sim.rehearse(samples.BY_ID["listing-sms"]["code"])["sms"]
    assert s["messages"] - s["duplicates"] == s["unique_recipients"]
    assert s["to_opted_out"] == 0 and s["duplicates"] > 100 and s["in_quiet_hours"] > 1000


def test_fixed_sms_has_no_repeats_or_night_sends():
    s = sim.rehearse(samples.BY_ID["listing-sms"]["fix"])["sms"]
    assert s["duplicates"] == 0 and s["in_quiet_hours"] == 0 and s["to_opted_out"] == 0


def test_retry_without_key_pays_twice_and_key_prevents_it():
    bad = sim.rehearse(samples.BY_ID["referral-refund"]["code"])["payments"]
    good = sim.rehearse(samples.BY_ID["referral-refund"]["fix"])["payments"]
    assert bad["double_paid_payees"] == 1 and bad["extra_cents"] == 25000
    assert good["double_paid_payees"] == 0 and good["records"] == 3


def test_rehearsal_refuses_unsafe_imports():
    with pytest.raises(ImportError):
        sim.rehearse("import os\n" + samples.SIG + "\n    return 1\n")


def test_rehearsal_is_deterministic():
    code = samples.BY_ID["listing-sms"]["code"]
    assert sim.rehearse(code) == sim.rehearse(code)


def test_eval_gate_passes_offline():
    r = evalrun.report()
    assert r["pass"] and r["gate"]["correct"] == r["gate"]["n"] == 15


def test_validators_reject_invented_number_and_false_approval():
    obs = sim.rehearse(samples.BY_ID["listing-sms"]["code"])
    f = rules.check(samples.BY_ID["listing-sms"]["code"])["findings"]
    assert validate.explanation({"summary": "99999 people", "next_step": "x"}, "BLOCK", f, obs)[0] is None
    assert validate.explanation({"summary": "x", "next_step": "approved"}, "BLOCK", f, obs)[0] is None


def test_fix_must_improve_and_keep_doing_something():
    o = rules.check(samples.BY_ID["referral-refund"]["code"])
    assert validate.fix(o, samples.BY_ID["referral-refund"]["code"])[0] is None
    assert validate.fix(o, samples.BY_ID["referral-refund"]["fix"])[0] is not None
