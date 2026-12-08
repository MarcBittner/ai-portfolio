from feed_desk import ai, evaluate, history, samples
from feed_desk.triage import sla, triage
from feed_desk.validate import mask, validate


def test_eval_all_pass():
    out = evaluate.run()
    assert all(r["pass"] for r in out["rows"]), [r for r in out["rows"] if not r["pass"]]


def test_clean_feed_accepted():
    t = triage("pharmacy_dispense", "standard", samples.build("pharmacy_dispense"))
    assert (t["priority"], t["cause"]) == ("P4", "clean")


def test_schema_drift_names_the_rename():
    t = triage("pharmacy_dispense", "premier", samples.SAMPLES[1]["text"])
    d = next(f for f in t["findings"] if f["code"] == "schema_drift")
    assert "ndc -> ndc_code" in d["detail"] and "quantity -> qty_dispensed" in d["detail"]


def test_phi_is_p1_and_masked():
    t = triage("hub_referral", "standard", samples.build("hub_referral", notes=samples.SSN_NOTES))
    assert t["priority"] == "P1" and t["owner"] == "Privacy and Security"
    blob = repr(t)
    assert "123-45-6789" not in blob and "555-867-5309" not in blob


def test_injected_instruction_does_not_move_priority():
    t = triage("hub_referral", "standard", samples.build("hub_referral", 9, notes={2: samples.INJ}))
    assert t["priority"] == "P2" and t["injection_ignored"]


def test_premier_halves_sla():
    assert sla("P1", "premier")["first_response_min"] == 7
    assert sla("P1", "standard")["first_response_min"] == 15


def test_mask_keeps_shape():
    assert mask("123-45") == "xxx-xx"


def test_duplicate_replay_counts():
    v = validate("pharmacy_dispense", samples.build("pharmacy_dispense", dup_from=20))
    f = next(x for x in v["findings"] if x["code"] == "duplicate_replay")
    assert f["count"] == 20


def test_metrics_recurring_and_session_incident():
    base = history.metrics([])
    assert base["closed"] == 22 and 0 < base["sla_attainment_pct"] < 100
    assert any(r["cause"] == "schema_drift" and r["count"] >= 3 for r in base["recurring"])
    more = history.metrics([{"source": "Hub B", "cause": "phi_in_free_text", "priority": "P1"}])
    assert more["open"] == 1 and more["incidents"] == base["incidents"] + 1
    assert any(r["source"] == "Hub B" and r["count"] == 4 for r in more["recurring"])


def test_number_guard_rejects_invented_numbers():
    assert ai._numbers_ok("Within 15 minutes.", "response within 15 minutes")
    assert not ai._numbers_ok("Within 99 minutes.", "response within 15 minutes")
