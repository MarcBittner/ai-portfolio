from radoncall import alerts, review
from radoncall.diagnose import approve, diagnose
from radoncall.evaluate import evaluate
from radoncall.incidents import BY_ID, INCIDENTS


def test_every_incident_diagnosed_and_gate_passes():
    assert [diagnose(i)["cause"] for i in INCIDENTS] == [i.truth for i in INCIDENTS]
    assert evaluate()["gate"] == "pass"


def test_action_needs_a_named_approver():
    assert not approve(BY_ID["INC-1"], "  ")["ran"]
    assert approve(BY_ID["INC-1"], "Sam")["ran"]
    assert not approve(BY_ID["INC-5"], "Sam")["ran"]


def test_every_template_review_can_be_filed():
    for i in INCIDENTS:
        v = review.verdict(i, review.template(i))
        assert v["can_file"], (i.id, v["checks"])


def test_bad_draft_is_blocked_on_every_count():
    i = BY_ID["INC-1"]
    assert not any(c["passed"] for c in review.check(i, review.blaming_example(i)))


def test_redaction_removes_identifiers_and_keeps_findings():
    red = review.redact(review.HL7_SAMPLE)
    assert not any(p in red for p in review.PHI)
    assert "nodule" in red


def test_symptom_alerts_beat_cause_alerts():
    r = alerts.compare()
    cause, burn = r["cause_thresholds"], r["slo_burn_rate"]
    assert burn["incidents_caught"] == burn["incidents"]
    assert cause["incidents_caught"] < cause["incidents"]
    assert burn["false_pages"] < cause["false_pages"]
