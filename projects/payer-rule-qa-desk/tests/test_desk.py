from fastapi.testclient import TestClient

from ruledesk import engine
from ruledesk.api import app
from ruledesk.data import CASES, PAYERS

client = TestClient(app)


def audit(case, **marks):
    return client.post("/api/audit", json={"case": case, "marks": marks}).json()


def test_audit_counts_caught_missed_and_false_alarms():
    result = audit("A", weeks="wrong", cpt="wrong")
    assert (result["errors"], result["caught"], result["false_alarms"]) == (1, 1, 1)
    assert audit("A")["caught"] == 0
    row = next(r for r in result["rows"] if r["field"] == "weeks")
    assert row["right"] == "4" and "4 weeks only" in row["evidence"]


def test_overcounted_therapy_would_have_gone_out_as_ready():
    result = audit("A")
    assert result["on_ai"].startswith("Ready") and "therapy 4 of 6" in result["on_record"]
    assert result["needs_person"]


def test_wrong_channel_invented_finding_and_phone_note_are_errors():
    assert audit("B", action="wrong", member_id="wrong")["caught"] == 2
    assert audit("C", neuro="wrong")["caught"] == 1
    assert audit("D", note_date="wrong")["caught"] == 1
    assert "note is 78 days old" in audit("D")["on_record"]


def test_clean_case_needs_no_person_and_unconfirmed_rule_does():
    assert not audit("F")["needs_person"]
    assert audit("E")["errors"] == 0 and audit("E")["needs_person"]


def rule(payer, source="", **changes):
    keys = ("pa_required", "min_weeks", "max_note_age", "neuro_required", "channel")
    body = {k: PAYERS[payer][k] for k in keys} | changes | {"payer": payer, "source": source}
    return client.post("/api/change", json=body).json()


def test_rule_change_flips_cases_and_needs_a_source():
    assert rule("north")["changed"] == 0
    sourced = rule("north", "Bulletin 1", min_weeks=8)
    assert sourced["changed"] == 1 and sourced["verified"]
    unsourced = rule("north", min_weeks=8)
    assert unsourced["changed"] == 3 and not unsourced["verified"]
    assert all("person" in c["after"] for c in unsourced["cases"])


def test_metrics_match_the_case_data():
    wrong = sum(len(engine.errors(c)) for c in CASES.values())
    found = engine.metrics()
    assert found["accuracy"] == round(100 * (36 - wrong) / 36)
    assert found["completeness"] == 100 and found["cases_with_errors"] == 4


def test_bad_input_is_refused_and_page_is_served():
    assert client.post("/api/audit", json={"case": "Z"}).status_code == 422
    assert client.get("/api/tree/Z").status_code == 422
    assert client.get("/").status_code == 200
